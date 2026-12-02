import {
  ChangeDetectionStrategy,
  Component,
  inject,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { HttpErrorResponse } from '@angular/common/http';
import {
  ApiService,
  type InferResponse,
  type LogPeticion,
  type Modelo,
  type Solicitud,
  type UsuarioAdmin,
} from '../../core/api.service';

type Tab = 'solicitudes' | 'usuarios' | 'inferencias' | 'modelos' | 'logs';

interface Credenciales {
  email: string;
  password?: string;
  api_key?: string;
}

@Component({
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [FormsModule],
  selector: 'app-admin',
  templateUrl: './admin.html',
  styleUrl: './admin.css',
})
export class Admin {
  private readonly api = inject(ApiService);

  protected readonly tab = signal<Tab>('solicitudes');
  protected readonly cargando = signal(false);
  protected readonly banner = signal<Credenciales | null>(null);
  protected readonly aviso = signal<string | null>(null);

  // solicitudes
  protected readonly solicitudes = signal<Solicitud[]>([]);
  protected readonly passAprobar = signal<Record<string, string>>({});
  protected readonly adminAprobar = signal<Record<string, boolean>>({});

  // usuarios
  protected readonly usuarios = signal<UsuarioAdmin[]>([]);
  protected readonly buscarUsuario = signal('');

  // listas de solo lectura
  protected readonly inferencias = signal<(InferResponse & { owner_email?: string })[]>([]);
  protected readonly modelos = signal<(Modelo & { owner_email?: string })[]>([]);
  protected readonly logs = signal<LogPeticion[]>([]);

  constructor() {
    this.cargar();
  }

  protected cambiar(t: Tab): void {
    if (this.tab() === t) return;
    this.tab.set(t);
    this.banner.set(null);
    this.aviso.set(null);
    this.cargar();
  }

  protected cargar(): void {
    this.cargando.set(true);
    const done = () => this.cargando.set(false);
    switch (this.tab()) {
      case 'solicitudes':
        this.api.adminSolicitudes(1, 'pending').subscribe({
          next: (r) => { this.solicitudes.set(r.items); done(); },
          error: done,
        });
        break;
      case 'usuarios':
        this.api.adminUsuarios(1, this.buscarUsuario().trim() || undefined).subscribe({
          next: (r) => { this.usuarios.set(r.items); done(); },
          error: done,
        });
        break;
      case 'inferencias':
        this.api.adminInferencias().subscribe({
          next: (r) => { this.inferencias.set(r.items); done(); },
          error: done,
        });
        break;
      case 'modelos':
        this.api.adminModelos().subscribe({
          next: (r) => { this.modelos.set(r.items); done(); },
          error: done,
        });
        break;
      case 'logs':
        this.api.adminLogs().subscribe({
          next: (r) => { this.logs.set(r.items); done(); },
          error: done,
        });
        break;
    }
  }

  // ---- solicitudes ----
  protected setPass(s: Solicitud, v: string): void {
    this.passAprobar.update((m) => ({ ...m, [s.requests_id]: v }));
  }

  protected setAdmin(s: Solicitud, v: boolean): void {
    this.adminAprobar.update((m) => ({ ...m, [s.requests_id]: v }));
  }

  protected aprobar(s: Solicitud): void {
    const pass = this.passAprobar()[s.requests_id]?.trim();
    this.api
      .aprobarSolicitud(s.requests_id, {
        password: pass || undefined,
        is_admin: !!this.adminAprobar()[s.requests_id],
      })
      .subscribe({
        next: (r) => {
          this.banner.set({ email: r.email, password: r.password, api_key: r.api_key });
          this.solicitudes.update((prev) => prev.filter((x) => x.requests_id !== s.requests_id));
        },
        error: (err: HttpErrorResponse) => this.aviso.set(err.error?.detail ?? 'No se pudo aprobar.'),
      });
  }

  protected rechazar(s: Solicitud): void {
    this.api.rechazarSolicitud(s.requests_id).subscribe({
      next: () => this.solicitudes.update((prev) => prev.filter((x) => x.requests_id !== s.requests_id)),
      error: () => this.aviso.set('No se pudo rechazar.'),
    });
  }

  // ---- usuarios ----
  protected activar(u: UsuarioAdmin, v: boolean): void {
    this.api.adminCambiarUsuario(u.users_id, { is_active: v }).subscribe({
      next: () => this.usuarios.update((prev) => prev.map((x) => (x.users_id === u.users_id ? { ...x, is_active: v } : x))),
      error: () => this.aviso.set('No se pudo actualizar.'),
    });
  }

  protected promover(u: UsuarioAdmin, v: boolean): void {
    this.api.adminCambiarUsuario(u.users_id, { is_admin: v }).subscribe({
      next: () => this.usuarios.update((prev) => prev.map((x) => (x.users_id === u.users_id ? { ...x, is_admin: v } : x))),
      error: () => this.aviso.set('No se pudo actualizar.'),
    });
  }

  private buscar(): void {
    this.cargar();
  }

  protected onBuscar(v: string): void {
    this.buscarUsuario.set(v);
    this.buscar();
  }

  // ---- helpers de presentacion ----
  protected fecha(valor: string | null): string {
    if (!valor) return '—';
    return new Date(valor).toLocaleString('es-ES', { dateStyle: 'short', timeStyle: 'short' });
  }

  protected cerrarBanner(): void {
    this.banner.set(null);
  }
}
