import {
  ApplicationConfig,
  inject,
  provideAppInitializer,
  provideBrowserGlobalErrorListeners,
  provideZonelessChangeDetection,
} from '@angular/core';
import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { provideRouter, withInMemoryScrolling, Router } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { AuthService, authInterceptor } from './core/auth.service';
import { routes } from './app.routes';

export const appConfig: ApplicationConfig = {
  providers: [
    provideBrowserGlobalErrorListeners(),
    provideZonelessChangeDetection(),
    provideHttpClient(withInterceptors([authInterceptor])),
    provideRouter(
      routes,
      withInMemoryScrolling({ anchorScrolling: 'enabled', scrollPositionRestoration: 'enabled' }),
    ),
    provideAppInitializer(async () => {
      const auth = inject(AuthService);
      const router = inject(Router);
      // si la sesion caduca en cualquier momento, limpiamos y vamos al login
      window.addEventListener('vozlab:unauthorized', async () => {
        await auth.logout();
        router.navigate(['/login']);
      });
      const ok = await firstValueFrom(auth.asegurarSesion());
      if (!ok) auth.limpiar();
    }),
  ],
};
