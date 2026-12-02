import {
  HttpClient,
  HttpErrorResponse,
  HttpHandlerFn,
  HttpEvent,
  HttpRequest,
} from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { Observable, firstValueFrom, of } from 'rxjs';
import { catchError, map, shareReplay, tap } from 'rxjs/operators';

export interface Perfil {
  users_id: string;
  email: string;
  name: string;
  is_admin: boolean;
}

type Estado = 'cargando' | 'autenticado' | 'anonimo';

@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly http = inject(HttpClient);
  private readonly base = '/api';
  private sondeo?: Observable<boolean>;

  readonly user = signal<Perfil | null>(null);
  readonly estado = signal<Estado>('cargando');

  readonly autenticado = computed(() => this.estado() === 'autenticado');
  readonly esAdmin = computed(() => !!this.user()?.is_admin);
  readonly nombre = computed(() => this.user()?.name ?? '');

  /** Valida la sesion (cookie) contra /auth/me. Nunca falla: devuelve false. */
  asegurarSesion(): Observable<boolean> {
    if (!this.sondeo) {
      this.sondeo = this.http.get<Perfil>(`${this.base}/auth/me`).pipe(
        map((perfil) => {
          this.user.set(perfil);
          this.estado.set('autenticado');
          return true;
        }),
        catchError(() => {
          this.estado.set('anonimo');
          return of(false);
        }),
        shareReplay(1),
      );
    }
    return this.sondeo;
  }

  login(email: string, password: string): Promise<boolean> {
    return firstValueFrom(
      this.http.post<Perfil>(`${this.base}/auth/login`, { email, password }),
    ).then((perfil) => {
      this.aplicarSesion(perfil);
      return true;
    });
  }

  async logout(): Promise<void> {
    try {
      await firstValueFrom(this.http.post<void>(`${this.base}/auth/logout`, {}));
    } catch {
      /* si falla el logout remoto, igual limpiamos el estado local */
    }
    this.limpiar();
  }

  private aplicarSesion(perfil: Perfil): void {
    this.user.set(perfil);
    this.estado.set('autenticado');
    this.sondeo = undefined;
  }

  limpiar(): void {
    this.user.set(null);
    this.estado.set('anonimo');
    this.sondeo = undefined;
  }
}

/** Adjunta la cookie de sesion (credenciales) y avisa si la sesion caduca. */
export function authInterceptor(
  req: HttpRequest<unknown>,
  next: HttpHandlerFn,
): Observable<HttpEvent<unknown>> {
  const conCredenciales = req.clone({ withCredentials: true });
  const esAuth = req.url.includes('/auth/');
  return next(conCredenciales).pipe(
    tap({
      error: (err: unknown) => {
        const status = err instanceof HttpErrorResponse ? err.status : 0;
        if (!esAuth && (status === 401 || status === 403)) {
          window.dispatchEvent(new CustomEvent('vozlab:unauthorized'));
        }
      },
    }),
  );
}

/** Redirige a /login si no hay sesion valida. */
export const authGuard: CanActivateFn = async () => {
  const auth = inject(AuthService);
  const router = inject(Router);
  const ok = await firstValueFrom(
    auth.estado() === 'autenticado' ? of(true) : auth.asegurarSesion(),
  );
  return ok ? true : router.createUrlTree(['/login']);
};

/** Solo administradores. */
export const adminGuard: CanActivateFn = async () => {
  const auth = inject(AuthService);
  const router = inject(Router);
  const ok = await firstValueFrom(auth.asegurarSesion());
  if (!ok) return router.createUrlTree(['/login']);
  return auth.esAdmin() ? true : router.createUrlTree(['/crear']);
};
