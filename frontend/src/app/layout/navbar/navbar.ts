import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  inject,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Router } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';

type Vista = 'crear' | 'audios' | 'modelos' | 'panel' | null;

@Component({
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [],
  selector: 'app-navbar',
  templateUrl: './navbar.html',
  styleUrl: './navbar.css',
})
export class Navbar {
  protected readonly vista = signal<Vista>('crear');
  protected readonly abierto = signal(false);

  protected readonly api = inject(ApiService);
  protected readonly auth = inject(AuthService);

  private readonly router = inject(Router);

  constructor() {
    this.sincronizar(this.router.url);
    this.router.events
      .pipe(takeUntilDestroyed(inject(DestroyRef)))
      .subscribe(() => this.sincronizar(this.router.url));
  }

  protected cambiar(vista: Exclude<Vista, null>): void {
    this.vista.set(vista);
    this.abierto.set(false);
    this.router.navigate(vista === 'panel' ? ['/admin'] : ['/', vista]);
  }

  protected toggle(): void {
    this.abierto.update((v) => !v);
  }

  protected ir(ruta: string): void {
    this.abierto.set(false);
    this.router.navigate([ruta]);
  }

  protected async salir(): Promise<void> {
    this.abierto.set(false);
    await this.auth.logout();
    this.api.modelos.set([]);
    this.api.historial.set([]);
    this.router.navigate(['/login']);
  }

  private sincronizar(url: string): void {
    if (url.startsWith('/admin')) {
      this.vista.set('panel');
      return;
    }
    const coincidencia = (['crear', 'audios', 'modelos'] as const).find(
      (v) => url.startsWith(`/${v}`),
    );
    // en rutas fuera de las pestañas (mi-cuenta…) no se resalta ninguna
    this.vista.set(coincidencia ?? null);
  }
}
