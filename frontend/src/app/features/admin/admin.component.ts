import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { API_BASE_URL } from '../../core/config/api.token';

type Tab = 'dashboard' | 'products' | 'profiles' | 'users';
interface Option {
  id: string;
  nombre: string;
}
interface Spec {
  code: string;
  label: string;
  type: string;
  unit: string | null;
}
interface Category extends Option {
  rol: string | null;
  specs: Spec[];
}
interface Product {
  id?: string;
  nombre: string;
  sku: string;
  categoria_id: string;
  marca_id: string | null;
  tipo_id: string;
  precio_base: string;
  imagen_url: string | null;
  activo: boolean;
  rol?: string;
  estado: string;
  fuente_verificacion: string | null;
  specs: Record<string, string | boolean | null>;
}
interface Rule {
  tipo_componente_codigo: string;
  porcentaje_min: number | null;
  porcentaje_max: number | null;
  obligatorio: boolean;
  prioridad: number | null;
}
interface Profile {
  id?: string;
  familia_id: string;
  codigo: string;
  nombre: string;
  descripcion: string | null;
  ram_minima_gb: number;
  requiere_gpu_dedicada: boolean;
  prioridad_cpu: number;
  prioridad_gpu: number;
  presupuesto_sugerido_min: number | null;
  presupuesto_sugerido_max: number | null;
  activo: boolean;
  reglas: Rule[];
}
interface User {
  email: string;
  role: string;
  confirmed: boolean;
}

@Component({
  selector: 'app-admin',
  imports: [FormsModule, RouterLink],
  templateUrl: './admin.component.html',
  styleUrl: './admin.component.scss',
})
export class AdminComponent {
  private readonly http = inject(HttpClient);
  private readonly base = inject(API_BASE_URL).replace(/\/+$/, '') + '/api/v1/admin';
  readonly sections: { key: Tab; title: string }[] = [
    { key: 'dashboard', title: 'Dashboard' },
    { key: 'products', title: 'Productos' },
    { key: 'profiles', title: 'Perfiles de uso' },
    { key: 'users', title: 'Usuarios' },
  ];
  readonly roles = ['CPU', 'PLACA', 'RAM', 'ALMACENAMIENTO', 'GPU', 'FUENTE', 'GABINETE'];
  readonly allowed = signal(false);
  readonly busy = signal(false);
  readonly error = signal('');
  readonly notice = signal('');
  tab: Tab = 'dashboard';
  counts = { active: 0, review: 0, no_image: 0, categories: {} as Record<string, number> };
  catalog: { categories: Category[]; brands: Option[]; types: Option[]; families: Option[] } = {
    categories: [],
    brands: [],
    types: [],
    families: [],
  };
  products: Product[] = [];
  profiles: Profile[] = [];
  users: User[] = [];
  product: Product | null = null;
  profile: Profile | null = null;
  page = 1;
  total = 0;
  moreUsers = false;
  q = '';
  category = '';
  brand = '';
  active = '';

  constructor() {
    void this.run(async () => {
      await this.get('/access');
      this.allowed.set(true);
      await this.load();
    });
  }

  get categoryRows() {
    return Object.entries(this.counts.categories);
  }
  get productCategory() {
    return this.catalog.categories.find((c) => c.id === this.product?.categoria_id);
  }

  async select(tab: Tab) {
    this.tab = tab;
    this.page = 1;
    this.product = null;
    this.profile = null;
    await this.run(() => this.load());
  }

  async reload(page = 1) {
    this.page = page;
    await this.run(() => this.load());
  }

  private async load() {
    if (this.tab === 'dashboard') this.counts = await this.get('/dashboard');
    if (this.tab === 'products' || this.tab === 'profiles')
      this.catalog = await this.get('/lookups');
    if (this.tab === 'products') {
      let params = new HttpParams().set('q', this.q).set('page', this.page);
      if (this.category) params = params.set('category', this.category);
      if (this.brand) params = params.set('brand', this.brand);
      if (this.active) params = params.set('active', this.active);
      const result = await this.get<{ items: Product[]; total: number }>('/products', params);
      this.products = result.items;
      this.total = result.total;
    }
    if (this.tab === 'profiles') this.profiles = await this.get('/profiles');
    if (this.tab === 'users') {
      const result = await this.get<{ items: User[]; has_next: boolean }>(
        '/users',
        new HttpParams().set('page', this.page),
      );
      this.users = result.items;
      this.moreUsers = result.has_next;
    }
  }

  editProduct(row?: Product) {
    this.product = row
      ? structuredClone(row)
      : {
          nombre: '',
          sku: '',
          categoria_id: '',
          marca_id: null,
          tipo_id: '',
          precio_base: '',
          imagen_url: null,
          estado: 'Por verificar',
          fuente_verificacion: null,
          activo: true,
          specs: {},
        };
  }

  async saveProduct() {
    if (!this.product || this.busy()) return;
    const { id, rol, specs, imagen_url, fuente_verificacion, ...fields } = this.product;
    const entries = this.productCategory?.specs ?? [];
    const payload = {
      ...fields,
      imagen_url: imagen_url || null,
      fuente_verificacion: fuente_verificacion || null,
      specs: Object.fromEntries(
        entries
          .filter((s) => s.code in specs)
          .map((s) => [s.code, specs[s.code] === '' ? null : specs[s.code]]),
      ),
    };
    await this.save('/products', payload, id);
  }

  editProfile(row?: Profile) {
    this.profile = row
      ? structuredClone(row)
      : {
          familia_id: '',
          codigo: '',
          nombre: '',
          descripcion: null,
          ram_minima_gb: 16,
          requiere_gpu_dedicada: false,
          prioridad_cpu: 5,
          prioridad_gpu: 5,
          presupuesto_sugerido_min: null,
          presupuesto_sugerido_max: null,
          activo: true,
          reglas: [],
        };
  }

  addRule(profile: Profile) {
    const role = this.roles.find(
      (r) => !profile.reglas.some((x) => x.tipo_componente_codigo === r),
    );
    if (role)
      profile.reglas.push({
        tipo_componente_codigo: role,
        porcentaje_min: null,
        porcentaje_max: null,
        obligatorio: false,
        prioridad: 5,
      });
  }

  async saveProfile() {
    if (!this.profile || this.busy()) return;
    const { id, reglas, ...fields } = this.profile;
    await this.save(
      '/profiles',
      {
        ...fields,
        reglas: reglas.map((r) => ({
          ...r,
          prioridad: r.prioridad ?? 5,
        })),
      },
      id,
    );
  }

  private async save(path: string, payload: object, id?: string) {
    await this.run(async () => {
      await firstValueFrom(
        this.http.request(id ? 'PUT' : 'POST', this.base + path + (id ? '/' + id : ''), {
          body: payload,
        }),
      );
      this.product = null;
      this.profile = null;
      this.notice.set('Cambios guardados.');
      await this.load();
    });
  }

  private get<T>(path: string, params?: HttpParams) {
    return firstValueFrom(this.http.get<T>(this.base + path, { params }));
  }

  private async run(task: () => Promise<void>) {
    this.busy.set(true);
    this.error.set('');
    this.notice.set('');
    try {
      await task();
    } catch (error) {
      if (error instanceof HttpErrorResponse) {
        this.error.set(
          error.status === 401
            ? 'Inicia sesión para entrar al panel.'
            : error.status === 403
              ? 'Tu cuenta no tiene acceso administrativo.'
              : (error.error?.error?.message ?? 'No se pudo completar la operación.'),
        );
      } else this.error.set('No se pudo completar la operación.');
    } finally {
      this.busy.set(false);
    }
  }
}
