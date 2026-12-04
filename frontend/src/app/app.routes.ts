import { Routes } from '@angular/router';
import { SavedConfigurationsComponent } from './features/account/saved-configurations.component';
import { AdvisorPageComponent } from './features/advisor/advisor-page/advisor-page.component';
import { CatalogListComponent } from './features/catalog/catalog-list/catalog-list.component';
import { ProductDetailComponent } from './features/catalog/product-detail/product-detail.component';
import { ConfiguratorPageComponent } from './features/configurator/configurator-page/configurator-page.component';
import { HomeComponent } from './features/home/home.component';
import { MainLayoutComponent } from './layouts/main-layout/main-layout.component';

export const routes: Routes = [
  {
    path: 'cuenta',
    loadComponent: () =>
      import('./features/account/account.component').then((m) => m.AccountComponent),
    title: 'SmartPC — Mi cuenta',
  },
  {
    path: '',
    component: MainLayoutComponent,
    children: [
      {
        path: 'admin',
        loadComponent: () =>
          import('./features/admin/admin.component').then((m) => m.AdminComponent),
        title: 'SmartPC — Administración',
      },
      {
        path: 'mis-configuraciones',
        component: SavedConfigurationsComponent,
        title: 'SmartPC — Mis configuraciones',
      },
      {
        path: '',
        component: HomeComponent,
        title: 'SmartPC — Inicio',
      },
      {
        path: 'catalogo',
        component: CatalogListComponent,
        title: 'SmartPC — Catálogo',
      },
      {
        path: 'catalogo/:identifier',
        component: ProductDetailComponent,
        title: 'SmartPC — Detalle de producto',
      },
      {
        path: 'configurador',
        component: ConfiguratorPageComponent,
        title: 'SmartPC — Configurador de PC',
      },
      {
        path: 'asesor',
        component: AdvisorPageComponent,
        title: 'SmartPC — Asesor por presupuesto',
      },
    ],
  },
  {
    path: '**',
    redirectTo: '',
  },
];
