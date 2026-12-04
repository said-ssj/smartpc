export type ComponentRole =
  'CPU' | 'PLACA' | 'RAM' | 'ALMACENAMIENTO' | 'GPU' | 'FUENTE' | 'GABINETE';

export type CatalogSortOption =
  'name_asc' | 'name_desc' | 'price_asc' | 'price_desc' | 'newest' | 'random';

export type TechnicalSheetReviewState = 'POR_VERIFICAR' | 'SIN_FICHA';

export interface CategorySummary {
  readonly id: string;
  readonly parent_id: string | null;
  readonly nombre: string;
  readonly slug: string;
  readonly acronimo: string | null;
  readonly posicion: number;
  readonly rol_configurador: ComponentRole | null;
  readonly es_componente_pc: boolean;
  readonly familia_tecnica: string | null;
  readonly productos_activos: number;
}

export interface CategoryListResponse {
  readonly total: number;
  readonly items: readonly CategorySummary[];
}

export interface BrandSummary {
  readonly id: string;
  readonly nombre: string;
  readonly slug: string;
  readonly logo_url: string | null;
  readonly descripcion: string | null;
  readonly productos_activos: number;
}

export interface BrandListResponse {
  readonly total: number;
  readonly items: readonly BrandSummary[];
}

export interface ProductCategoryRef {
  readonly id: string;
  readonly nombre: string;
  readonly slug: string;
  readonly rol_configurador: ComponentRole | null;
  readonly es_componente_pc: boolean;
  readonly familia_tecnica: string | null;
}

export interface ProductBrandRef {
  readonly id: string;
  readonly nombre: string;
  readonly slug: string;
}

export interface ProductImage {
  readonly id: string;
  readonly url: string;
  readonly texto_alternativo: string | null;
  readonly posicion: number;
  readonly principal: boolean;
  readonly origen_url: string;
  readonly requiere_revision_url: boolean;
  readonly aviso_url: string | null;
}

export interface ProductListItem {
  readonly compatibility_status?: 'POR_VERIFICAR' | 'CONDICIONAL';
  readonly id: string;
  readonly sku: string;
  readonly nombre: string;
  readonly slug: string;
  readonly precio_base: string;
  readonly moneda_referencia: string;
  readonly categoria: ProductCategoryRef;
  readonly marca: ProductBrandRef | null;
  readonly imagen_principal: ProductImage | null;
  readonly tiene_ficha_tecnica: boolean;
  readonly estado_revision_tecnica: TechnicalSheetReviewState;
}

export interface PaginationMeta {
  readonly page: number;
  readonly page_size: number;
  readonly total_items: number;
  readonly total_pages: number;
  readonly has_next: boolean;
  readonly has_prev: boolean;
}

export interface ProductListResponse {
  readonly items: readonly ProductListItem[];
  readonly pagination: PaginationMeta;
  readonly sort: CatalogSortOption;
  readonly moneda_referencia: string;
}

export interface PublicTechnicalAttribute {
  readonly codigo: string;
  readonly familia: string | null;
  readonly clave: string | null;
  readonly etiqueta: string;
  readonly tipo_dato: 'TEXTO' | 'NUMERO' | 'BOOLEANO';
  readonly valor_original: string | boolean;
  readonly unidad_original: string | null;
  readonly valor_normalizado: string | boolean;
  readonly unidad_normalizada: string | null;
  readonly tipo_metrica_potencia: string | null;
  readonly origen_dato: string;
  readonly notas_conversion: readonly string[];
}

export interface TechnicalSheet {
  readonly estado_revision: TechnicalSheetReviewState;
  readonly origen_datos: 'CATALOGO_COMERCIAL_EAV' | 'EAV_LEGACY' | 'MIXTO' | 'SIN_DATOS';
  readonly completa: boolean;
  readonly aviso_procedencia: string;
  readonly total_atributos: number;
  readonly atributos: readonly PublicTechnicalAttribute[];
}

export interface ProductDetailResponse {
  readonly id: string;
  readonly sku: string;
  readonly nombre: string;
  readonly slug: string;
  readonly descripcion: string | null;
  readonly precio_base: string;
  readonly moneda_referencia: string;
  readonly categoria: ProductCategoryRef;
  readonly marca: ProductBrandRef | null;
  readonly tipo_codigo: string;
  readonly galeria: readonly ProductImage[];
  readonly ficha_tecnica: TechnicalSheet;
}

export interface TechnicalFilterFacet {
  readonly codigo: string;
  readonly familia: string;
  readonly clave: string;
  readonly etiqueta: string;
  readonly tipo_dato: 'TEXTO' | 'NUMERO' | 'BOOLEANO';
  readonly unidad: string | null;
  readonly valores_texto: readonly string[];
  readonly min_valor: string | null;
  readonly max_valor: string | null;
  readonly valores_booleano: readonly boolean[];
}

export interface TechnicalFiltersResponse {
  readonly categoria_slug: string | null;
  readonly total: number;
  readonly facets: readonly TechnicalFilterFacet[];
}

export interface CatalogQueryParams {
  readonly seed?: number;
  readonly q?: string | null;
  readonly category?: string | null;
  readonly brand?: string | null;
  readonly role?: ComponentRole | null;
  readonly only_pc_components?: boolean | null;
  readonly min_price?: string | null;
  readonly max_price?: string | null;
  readonly attr_text?: readonly string[];
  readonly attr_bool?: readonly string[];
  readonly attr_min?: readonly string[];
  readonly attr_max?: readonly string[];
  readonly sort?: CatalogSortOption;
  readonly page?: number;
  readonly page_size?: number;
}
