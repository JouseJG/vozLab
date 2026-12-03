import {
  ChangeDetectionStrategy,
  Component,
  inject,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { HttpErrorResponse } from '@angular/common/http';
import { ApiService, type ApiKeyMeta } from '../../core/api.service';

@Component({
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [FormsModule],
  selector: 'app-mi-cuenta',
  templateUrl: './mi-cuenta.html',
  styleUrl: './mi-cuenta.css',
})
export class MiCuenta {
  private readonly api = inject(ApiService);

  protected readonly claves = signal<ApiKeyMeta[]>([]);
  protected readonly nuevoNombre = signal('');
  protected readonly creando = signal(false);
  protected readonly claveRecien = signal<string | null>(null);
  protected readonly aviso = signal<string | null>(null);

  protected readonly actual = signal('');
  protected readonly nueva = signal('');
  protected readonly repite = signal('');
  protected readonly passMsg = signal<string | null>(null);
  protected readonly passError = signal<string | null>(null);
  protected readonly guardando = signal(false);

  constructor() {
    this.cargar();
  }

  private cargar(): void {
    this.api.misClaves().subscribe({
      next: (res) => this.claves.set(res.items ?? []),
      error: () => this.claves.set([]),
    });
  }

  protected crear(): void {
    const nombre = this.nuevoNombre().trim() || 'API';
    if (this.creando()) return;
    this.creando.set(true);
    this.aviso.set(null);
    this.api.crearClave(nombre).subscribe({
      next: (res) => {
        this.claveRecien.set(res.api_key);
        this.nuevoNombre.set('');
        this.creando.set(false);
        this.cargar();
      },
      error: (err: HttpErrorResponse) => {
        this.aviso.set(err.error?.detail ?? 'No se pudo crear la clave.');
        this.creando.set(false);
      },
    });
  }

  protected revocar(id: string): void {
    this.api.revocarClave(id).subscribe({
      next: () => this.claves.update((prev) => prev.filter((k) => k.key_id !== id)),
      error: () => this.aviso.set('No se pudo revocar la clave.'),
    });
  }

  protected copiar(): void {
    const clave = this.claveRecien();
    if (clave) void navigator.clipboard?.writeText(clave);
  }

  protected fecha(valor: string | null): string {
    if (!valor) return '—';
    return new Date(valor).toLocaleDateString('es-ES', {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
    });
  }

  protected get passLista(): boolean {
    return this.actual().length > 0 && this.nueva().length >= 8 && this.nueva() === this.repite();
  }

  protected cambiarPass(): void {
    if (!this.passLista || this.guardando()) return;
    this.guardando.set(true);
    this.passMsg.set(null);
    this.passError.set(null);
    this.api.cambiarContrasena(this.actual(), this.nueva()).subscribe({
      next: () => {
        this.actual.set('');
        this.nueva.set('');
        this.repite.set('');
        this.passMsg.set('Contraseña actualizada.');
        this.guardando.set(false);
      },
      error: (err: HttpErrorResponse) => {
        this.passError.set(err.error?.detail ?? 'No se pudo cambiar la contraseña.');
        this.guardando.set(false);
      },
    });
  }
}
