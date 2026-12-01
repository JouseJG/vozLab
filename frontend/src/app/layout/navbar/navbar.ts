import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  inject,
  signal,
} from '@angular/core';
import { DecimalPipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ApiService, apiKey } from '../../core/api.service';

type Vista = 'crear' | 'audios' | 'modelos';

@Component({
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [DecimalPipe, FormsModule],
  selector: 'app-navbar',
  templateUrl: './navbar.html',
  styleUrl: './navbar.css',
})
export class Navbar {
  protected readonly creditos = 7140;
  protected readonly vista = signal<Vista>('crear');
  protected readonly abierto = signal(false);

  protected readonly api = inject(ApiService);
  protected readonly claveTemporal = signal('');
  protected readonly claveGuardada = signal<string | null>(null);

  private readonly router = inject(Router);

  constructor() {
    this.sincronizar(this.router.url);
    this.router.events
      .pipe(takeUntilDestroyed(inject(DestroyRef)))
      .subscribe(() => this.sincronizar(this.router.url));
  }

  protected cambiar(vista: Vista): void {
    this.vista.set(vista);
    this.router.navigate(['/', vista]);
  }

  protected toggle(): void {
    if (!this.abierto()) {
      this.claveTemporal.set('');
      this.claveGuardada.set(this.ocultar(apiKey()));
    }
    this.abierto.update((v) => !v);
  }

  protected guardar(): void {
    const clave = this.claveTemporal().trim();
    if (!clave) return;
    this.api.probar(clave);
    this.claveTemporal.set('');
    this.abierto.set(false);
  }

  private ocultar(clave: string | null): string | null {
    if (!clave || clave.length < 8) return clave;
    return `${clave.slice(0, 4)}…${clave.slice(-4)}`;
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
