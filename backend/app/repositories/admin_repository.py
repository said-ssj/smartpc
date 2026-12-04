"""Persistence for administrator catalog operations."""

from decimal import Decimal, InvalidOperation
from uuid import uuid4

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import selectinload

from app.core.exceptions import AppError
from app.functional.component_roles import classify_category
from app.functional.provenance import classify_image_url
from app.functional.technical_dictionary import (
    ADMIN_REVIEW_SOURCE_CODE,
    CATALOG_TECH_BY_CODE,
    is_private_attribute_code,
)
from app.models.catalog import (
    AtributoTecnico,
    Categoria,
    FamiliaPerfilAsesoria,
    ImagenProducto,
    Marca,
    PerfilAsesoria,
    Producto,
    ReglaPresupuestoPerfil,
    TipoProducto,
    ValorAtributoProducto,
)


def fail(message, status=422):
    raise AppError(message, status_code=status, code="admin_invalid_record")


def fields(category):
    classification = classify_category(category.slug, category.nombre)
    return [
        spec
        for spec in CATALOG_TECH_BY_CODE.values()
        if spec.family == classification.technical_family
        and not is_private_attribute_code(spec.catalog_tech_code)
    ]


def lookups(db):
    categories = db.scalars(select(Categoria).order_by(Categoria.nombre)).all()
    return {
        "categories": [
            {
                "id": c.id,
                "nombre": c.nombre,
                "rol": classify_category(c.slug, c.nombre).role,
                "specs": [
                    {
                        "code": s.catalog_tech_code,
                        "label": s.label,
                        "type": s.value_type,
                        "unit": s.unit,
                    }
                    for s in fields(c)
                ],
            }
            for c in categories
        ],
        **{
            key: [
                {"id": x.id, "nombre": getattr(x, label)}
                for x in db.scalars(select(model).order_by(getattr(model, label)))
            ]
            for key, model, label in (
                ("brands", Marca, "nombre"),
                ("types", TipoProducto, "codigo"),
                ("families", FamiliaPerfilAsesoria, "nombre"),
            )
        },
    }


def _product_row(p):
    source = next(
        (
            v.valor_texto
            for v in p.valores_atributo
            if v.atributo.codigo == ADMIN_REVIEW_SOURCE_CODE
        ),
        None,
    )
    specs = {
        v.atributo.codigo: (
            v.valor_texto
            if v.valor_texto is not None
            else str(v.valor_numero)
            if v.valor_numero is not None
            else v.valor_booleano
        )
        for v in p.valores_atributo
        if not is_private_attribute_code(v.atributo.codigo)
    }
    image = next(iter(p.imagenes), None)
    return {
        "id": p.id,
        "nombre": p.nombre,
        "sku": p.sku,
        "categoria_id": p.categoria_id,
        "marca_id": p.marca_id,
        "tipo_id": p.tipo_id,
        "activo": p.activo,
        "precio_base": str(p.precio_base),
        "imagen_url": image.url if image else None,
        "rol": classify_category(p.categoria.slug, p.categoria.nombre).role,
        "estado": "Verificada" if source and specs else "Por verificar" if specs else "Sin ficha",
        "fuente_verificacion": source,
        "specs": specs,
    }


def _product_query():
    return select(Producto).options(
        selectinload(Producto.imagenes),
        selectinload(Producto.categoria),
        selectinload(Producto.valores_atributo).selectinload(ValorAtributoProducto.atributo),
    )


def dashboard(db):
    rows = [_product_row(p) for p in db.scalars(_product_query().where(Producto.activo.is_(True)))]
    categories = {c.id: c.nombre for c in db.scalars(select(Categoria))}
    counts = {}
    for item in rows:
        name = categories[item["categoria_id"]]
        counts[name] = counts.get(name, 0) + 1
    return {
        "active": len(rows),
        "review": sum(r["estado"] == "Por verificar" for r in rows),
        "no_image": sum(not r["imagen_url"] for r in rows),
        "categories": counts,
    }


def list_products(db, q, category, brand, active, page):
    filters = []
    if q.strip():
        term = f"%{q.strip()}%"
        filters.append(or_(Producto.nombre.ilike(term), Producto.sku.ilike(term)))
    if category:
        filters.append(Producto.categoria_id == category)
    if brand:
        filters.append(Producto.marca_id == brand)
    if active is not None:
        filters.append(Producto.activo.is_(active))
    total = db.scalar(select(func.count()).select_from(Producto).where(*filters))
    items = db.scalars(
        _product_query()
        .where(*filters)
        .order_by(Producto.nombre, Producto.id)
        .limit(20)
        .offset((page - 1) * 20)
    )
    return {"items": [_product_row(p) for p in items], "total": total}


def product_detail(db, product_id):
    product = db.scalar(_product_query().where(Producto.id == product_id))
    if product is None:
        fail("Producto no encontrado.", 404)
    return _product_row(product)


def _typed(spec, value):
    if spec.value_type == "BOOLEANO" and isinstance(value, bool):
        return {"valor_booleano": value}
    if spec.value_type == "TEXTO" and isinstance(value, str) and 0 < len(value.strip()) <= 500:
        return {"valor_texto": value.strip()}
    if spec.value_type == "NUMERO" and isinstance(value, str):
        try:
            number = Decimal(value)
            if (
                number.is_finite()
                and abs(number) < 10**14
                and number == number.quantize(Decimal(".0001"))
                and (not spec.integer_only or number == int(number))
                and (not spec.positive_only or number > 0)
            ):
                return {"valor_numero": number}
        except InvalidOperation:
            pass
    fail(f"Valor inválido para {spec.label}.")


def save_product(db, product_id, data, specs, image_url, now, new_id, state, source):
    category = db.get(Categoria, data["categoria_id"])
    if category is None:
        fail("La categoría no existe.")
    allowed = {spec.catalog_tech_code: spec for spec in fields(category)}
    if set(specs) - allowed.keys():
        fail("Hay especificaciones que no corresponden a la categoría.")
    product = db.get(Producto, product_id, with_for_update=True) if product_id else None
    if product_id and product is None:
        fail("Producto no encontrado.", 404)
    if product and product.categoria_id != category.id:
        old = db.get(Categoria, product.categoria_id)
        if (
            classify_category(old.slug, old.nombre).role
            != classify_category(category.slug, category.nombre).role
        ):
            fail("Cambiar el rol rompería referencias guardadas. Crea otro producto.")
    previous = _product_row(product)["specs"] if product is not None else {}
    remaining = {code for code, value in {**previous, **specs}.items() if value is not None}
    if state == "Sin ficha" and remaining:
        fail("Quita las especificaciones antes de marcar el producto como Sin ficha.")
    if state == "Verificada":
        if not source or not source.startswith("https://") or len(source) > 500 or not remaining:
            fail("Para verificar una ficha agrega especificaciones y una fuente HTTPS.")
        role = classify_category(category.slug, category.nombre).role
        required = {
            "CPU": {"socket", "cores", "threads"},
            "PLACA": {"socket", "chipset", "memory_type", "memory_slots"},
            "RAM": {"memory_type", "capacity_gb", "speed_mts"},
        }.get(role, set())
        if any(code not in remaining for code, spec in allowed.items() if spec.key in required):
            fail("Completa los campos esenciales de la categoría antes de verificar la ficha.")
    if product is None:
        product = Producto(
            id=new_id, slug=f"producto-{new_id}", moneda_referencia="PEN", created_at=now
        )
        db.add(product)
    for key, value in data.items():
        setattr(product, key, value)
    product.updated_at = now
    db.flush()
    review_source = source if state == "Verificada" else None
    for code, value in {**specs, ADMIN_REVIEW_SOURCE_CODE: review_source}.items():
        spec = allowed.get(code)
        attr = db.scalar(select(AtributoTecnico).where(AtributoTecnico.codigo == code))
        if attr is None:
            if value is None:
                continue
            attr = AtributoTecnico(
                id=uuid4(),
                codigo=code,
                nombre=spec.label if spec else "Fuente de revisión administrativa",
                tipo_dato=spec.value_type if spec else "TEXTO",
                unidad=spec.unit if spec else None,
                filtrable=False,
                created_at=now,
                updated_at=now,
            )
            db.add(attr)
            db.flush()
        existing = db.scalar(
            select(ValorAtributoProducto).where(
                ValorAtributoProducto.producto_id == product.id,
                ValorAtributoProducto.atributo_id == attr.id,
            )
        )
        if value is None:
            if existing:
                db.delete(existing)
            continue
        typed = _typed(spec, value) if spec else {"valor_texto": value}
        row = existing or ValorAtributoProducto(
            id=uuid4(),
            producto_id=product.id,
            atributo_id=attr.id,
            created_at=now,
        )
        for field in ("valor_texto", "valor_numero", "valor_booleano"):
            setattr(row, field, typed.get(field))
        row.updated_at = now
        db.add(row)
    image = next(iter(product.imagenes), None)
    if image_url:
        if not image_url.startswith("https://"):
            fail("La imagen debe usar HTTPS.")
        if image is None:
            image = ImagenProducto(
                id=uuid4(), producto_id=product.id, principal=True, posicion=0, created_at=now
            )
            db.add(image)
        image.url = image_url
        image.texto_alternativo = product.nombre
        image.origen_url = classify_image_url(image_url).value
        image.updated_at = now
    elif image:
        db.delete(image)
    return {"id": product.id}


def profiles(db):
    all_rules = {}
    for rule in db.scalars(select(ReglaPresupuestoPerfil)):
        all_rules.setdefault(rule.perfil_id, []).append(
            {
                key: getattr(rule, key)
                for key in (
                    "tipo_componente_codigo",
                    "porcentaje_min",
                    "porcentaje_max",
                    "obligatorio",
                    "prioridad",
                )
            }
        )
    return [
        {
            **{
                key: getattr(p, key)
                for key in (
                    "id",
                    "familia_id",
                    "codigo",
                    "nombre",
                    "descripcion",
                    "ram_minima_gb",
                    "activo",
                    "requiere_gpu_dedicada",
                    "prioridad_cpu",
                    "prioridad_gpu",
                    "presupuesto_sugerido_min",
                    "presupuesto_sugerido_max",
                )
            },
            "reglas": all_rules.get(p.id, []),
        }
        for p in db.scalars(select(PerfilAsesoria).order_by(PerfilAsesoria.nombre))
    ]


def save_profile(db, profile_id, data, rules, now, new_id):
    profile = db.get(PerfilAsesoria, profile_id, with_for_update=True) if profile_id else None
    if profile_id and profile is None:
        fail("Perfil no encontrado.", 404)
    if profile is None:
        profile = PerfilAsesoria(id=new_id, created_at=now)
        db.add(profile)
    for key, value in data.items():
        setattr(profile, key, value)
    profile.updated_at = now
    db.flush()
    db.execute(delete(ReglaPresupuestoPerfil).where(ReglaPresupuestoPerfil.perfil_id == profile.id))
    db.add_all(
        ReglaPresupuestoPerfil(id=uuid4(), perfil_id=profile.id, created_at=now, **rule)
        for rule in rules
    )
    return {"id": profile.id}
