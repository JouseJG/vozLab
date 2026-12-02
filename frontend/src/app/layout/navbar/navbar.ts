import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  inject,
  signal,
} from '@angular/core';
import { DecimalPipe } from '@angular/common';
import { Router } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';

type Vista = 'crear' | 'audios' | 'modelos';

@Component({
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [DecimalPipe],
  selector: 'app-navbar',
  templateUrl: './navbar.html',
  styleUrl: './navbar.css',
})
export class Navbar {
  protected readonly creditos = 7140;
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

  protected cambiar(vista: Vista): void {
    this.vista.set(vista);
    this.abierto.set(false);
    this.router.navigate(['/', vista]);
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
    const coincidencia = (['crear', 'audios', 'modelos'] as const).find(
      (v) => url.startsWith(`/${v}`),
    );
    if (coincidencia) {
      this.vista.set(coincidencia);
    }
  }
}
