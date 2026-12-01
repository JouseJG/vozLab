import { Routes } from '@angular/router';

export const routes: Routes = [
  { path: '', pathMatch: 'full', redirectTo: 'crear' },
  {
    path: 'crear',
    loadComponent: () => import('./pages/crear/crear').then((m) => m.Crear),
  },
  {
    path: 'audios',
    loadComponent: () => import('./pages/audios/audios').then((m) => m.Audios),
  },
  {
    path: 'modelos',
    loadComponent: () =>
      import('./pages/modelos/modelos').then((m) => m.Modelos),
  },
  {
    path: 'modelos/entrenar',
    loadComponent: () =>
      import('./pages/modelos/entrenar/entrenar').then((m) => m.Entrenar),
  },
];
