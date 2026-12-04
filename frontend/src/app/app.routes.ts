import { Routes } from '@angular/router';
import { adminGuard, authGuard } from './core/auth.service';

export const routes: Routes = [
  { path: '', pathMatch: 'full', redirectTo: 'crear' },
  {
    path: 'login',
    loadComponent: () => import('./pages/login/login').then((m) => m.Login),
  },
  {
    path: 'docs',
    loadComponent: () => import('./pages/docs/docs').then((m) => m.Docs),
  },
  {
    path: 'solicitar',
    loadComponent: () =>
      import('./pages/solicitar/solicitar').then((m) => m.Solicitar),
  },
  {
    path: 'crear',
    canActivate: [authGuard],
    loadComponent: () => import('./pages/crear/crear').then((m) => m.Crear),
  },
  {
    path: 'audios',
    canActivate: [authGuard],
    loadComponent: () => import('./pages/audios/audios').then((m) => m.Audios),
  },
  {
    path: 'modelos',
    canActivate: [authGuard],
    loadComponent: () =>
      import('./pages/modelos/modelos').then((m) => m.Modelos),
  },
  {
    path: 'modelos/entrenar',
    canActivate: [authGuard],
    loadComponent: () =>
      import('./pages/modelos/entrenar/entrenar').then((m) => m.Entrenar),
  },
  {
    path: 'mi-cuenta',
    canActivate: [authGuard],
    loadComponent: () =>
      import('./pages/mi-cuenta/mi-cuenta').then((m) => m.MiCuenta),
  },
  {
    path: 'admin',
    canActivate: [adminGuard],
    loadComponent: () =>
      import('./pages/admin/admin').then((m) => m.Admin),
  },
  { path: '**', redirectTo: 'crear' },
];
