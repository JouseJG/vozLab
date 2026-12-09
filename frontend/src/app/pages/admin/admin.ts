import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  signal,
  TemplateRef,
  viewChild,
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
import { Columna, TablaComponent } from '../../shared/tabla/tabla';

type Tab = 'solicitudes' | 'usuarios' | 'inferencias' | 'modelos' | 'logs';
type FilaInfer = InferResponse & { owner_email?: string };
type FilaModelo = Modelo & { owner_email?: string };

interface Credenciales {
  email: string;
  password?: string;
  api_key?: string;
  emailSent?: boolean;
}

@Component({
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [FormsModule, TablaComponent],
  selector: 'app-admin',
  templateUrl: './admin.html',
  styleUrl: './admin.css',
})
export class Admin {
  private readonly api = inject(ApiService);
  private readonly limite = 12;

  protected readonly tab = signal<Tab>('solicitudes');
  protected readonly cargando = signal(false);
  protected readonly banner = signal<Credenciales | null>(null);
  protected readonly aviso = signal<string | null>(null);
  protected readonly copiado = signal<string | null>(null);

  // solicitudes
  protected readonly solicitudes = signal<Solicitud[]>([]);
  protected readonly adminAprobar = signal<Record<string, boolean>>({});

  // usuarios
  protected readonly usuarios = signal<UsuarioAdmin[]>([]);
  protected readonly buscarUsuario = signal('');
  protected readonly confirmarAdmin = signal<{ user: UsuarioAdmin; valor: boolean } | null>(null);

  // inferencias
  protected readonly inferencias = signal<FilaInfer[]>([]);
  protected readonly infEstado = signal('');
  protected readonly infTipo = signal('');
  protected readonly infOwner = signal('');
  protected readonly infDesde = signal('');
  protected readonly infHasta = signal('');
  protected readonly infPag = signal(1);
  protected readonly infTotal = signal(0);
  protected readonly infPaginas = signal(1);

  // modelos
  protected readonly modelos = signal<FilaModelo[]>([]);
  protected readonly modEstado = signal('');
  protected readonly modTipo = signal('');
  protected readonly modPag = signal(1);
  protected readonly modTotal = signal(0);
  protected readonly modPaginas = signal(1);

  // logs
  protected readonly logs = signal<LogPeticion[]>([]);
  protected readonly logBusqueda = signal('');
  protected readonly logEmail = signal('');
  protected readonly logCodigo = signal('');
  protected readonly logPag = signal(1);
  protected readonly logTotal = signal(0);
  protected readonly logPaginas = signal(1);

  // crear modelo VC a mano (admin)
  protected readonly mostrandoVC = signal(false);
  protected readonly nombreVC = signal('');
  protected readonly langVC = signal('e');
  protected readonly publicoVC = signal(true);
  protected readonly fichPesos = signal<File | null>(null);
  protected readonly fichIndex = signal<File | null>(null);
  protected readonly creandoVC = signal(false);

  // templates (siempre presentes en el DOM)
  private readonly infPrincipal = viewChild.required<TemplateRef<{ $implicit: FilaInfer }>>('infPrincipal');
  private readonly infTipoC = viewChild.required<TemplateRef<{ $implicit: FilaInfer }>>('infTipoC');
  private readonly infUsuario = viewChild.required<TemplateRef<{ $implicit: FilaInfer }>>('infUsuario');
  private readonly infEstadoC = viewChild.required<TemplateRef<{ $implicit: FilaInfer }>>('infEstadoC');
  private readonly infFechaC = viewChild.required<TemplateRef<{ $implicit: FilaInfer }>>('infFechaC');

  private readonly modPrincipal = viewChild.required<TemplateRef<{ $implicit: FilaModelo }>>('modPrincipal');
  private readonly modTipoC = viewChild.required<TemplateRef<{ $implicit: FilaModelo }>>('modTipoC');
  private readonly modAcceso = viewChild.required<TemplateRef<{ $implicit: FilaModelo }>>('modAcceso');
  private readonly modEstadoC = viewChild.required<TemplateRef<{ $implicit: FilaModelo }>>('modEstadoC');

  private readonly logPrincipal = viewChild.required<TemplateRef<{ $implicit: LogPeticion }>>('logPrincipal');
  private readonly logCodigoC = viewChild.required<TemplateRef<{ $implicit: LogPeticion }>>('logCodigoC');
  private readonly logMs = viewChild.required<TemplateRef<{ $implicit: LogPeticion }>>('logMs');
  private readonly logFechaC = viewChild.required<TemplateRef<{ $implicit: LogPeticion }>>('logFechaC');

  protected readonly columnasInf = computed<Columna<FilaInfer>[]>(() => [
    { clave: 'inferencia', etiqueta: 'Inferencia', clase: 'audio', celda: this.infPrincipal() },
    { clave: 'tipo', etiqueta: 'Tipo', clase: 'tiny', celda: this.infTipoC() },
    { clave: 'usuario', etiqueta: 'Usuario', clase: 'medio', celda: this.infUsuario() },
    { clave: 'estado', etiqueta: 'Estado', clase: 'tiny', celda: this.infEstadoC() },
    { clave: 'fecha', etiqueta: 'Creado', clase: 'tiny', celda: this.infFechaC() },
  ]);

  protected readonly columnasMod = computed<Columna<FilaModelo>[]>(() => [
    { clave: 'modelo', etiqueta: 'Modelo', clase: 'audio', celda: this.modPrincipal() },
    { clave: 'tipo', etiqueta: 'Tipo', clase: 'tiny', celda: this.modTipoC() },
    { clave: 'acceso', etiqueta: 'Acceso', clase: 'tiny', celda: this.modAcceso() },
    { clave: 'estado', etiqueta: 'Estado', clase: 'tiny', celda: this.modEstadoC() },
  ]);

  protected readonly columnasLog = computed<Columna<LogPeticion>[]>(() => [
    { clave: 'peticion', etiqueta: 'Petición', clase: 'audio', celda: this.logPrincipal() },
    { clave: 'codigo', etiqueta: 'Código', clase: 'tiny', celda: this.logCodigoC() },
    { clave: 'tiempo', etiqueta: 'ms', clase: 'tiny', celda: this.logMs() },
    { clave: 'fecha', etiqueta: 'Creado', clase: 'tiny', celda: this.logFechaC() },
  ]);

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
        this.api.adminSolicitudes(1, 'pending', this.limite).subscribe({
          next: (r) => { this.solicitudes.set(r.items); done(); },
          error: done,
        });
        break;
      case 'usuarios':
        this.api.adminUsuarios(1, this.buscarUsuario().trim() || undefined, this.limite).subscribe({
          next: (r) => { this.usuarios.set(r.items); done(); },
          error: done,
        });
        break;
      case 'inferencias':
        this.api.adminInferencias(this.infPag(), {
          status: this.infEstado() || null,
          type: this.infTipo() || null,
          owner: this.infOwner().trim() || null,
          dateFrom: this.infDesde() || null,
          dateTo: this.infHasta() || null,
          limit: this.limite,
        }).subscribe({
          next: (r) => { this.inferencias.set(r.items); this.infPag.set(r.page); this.infTotal.set(r.total); this.infPaginas.set(r.pages); done(); },
          error: done,
        });
        break;
      case 'modelos':
        this.api.adminModelos(this.modPag(), { status: this.modEstado() || null, type: this.modTipo() || null, limit: this.limite }).subscribe({
          next: (r) => { this.modelos.set(r.items); this.modPag.set(r.page); this.modTotal.set(r.total); this.modPaginas.set(r.pages); done(); },
          error: done,
        });
        break;
      case 'logs':
        this.api.adminLogs(this.logPag(), {
          search: this.logBusqueda().trim() || null,
          email: this.logEmail().trim() || null,
          code: this.logCodigo().trim() ? Number(this.logCodigo()) : null,
          limit: this.limite,
        }).subscribe({
          next: (r) => { this.logs.set(r.items); this.logPag.set(r.page); this.logTotal.set(r.total); this.logPaginas.set(r.pages); done(); },
          error: done,
        });
        break;
    }
  }

  // ---- filtros / paginación ----
  protected setFiltro(t: Tab, clave: string, valor: string): void {
    if (t === 'inferencias') {
      clave === 'estado' ? this.infEstado.set(valor) : this.infTipo.set(valor);
      this.infPag.set(1);
    } else {
      clave === 'estado' ? this.modEstado.set(valor) : this.modTipo.set(valor);
      this.modPag.set(1);
    }
    this.cargar();
  }

  protected cambiarPag(t: Tab, dir: -1 | 1): void {
    if (t === 'inferencias') {
      const p = this.infPag() + dir;
      if (p < 1 || p > this.infPaginas()) return;
      this.infPag.set(p);
    } else if (t === 'modelos') {
      const p = this.modPag() + dir;
      if (p < 1 || p > this.modPaginas()) return;
      this.modPag.set(p);
    } else {
      const p = this.logPag() + dir;
      if (p < 1 || p > this.logPaginas()) return;
      this.logPag.set(p);
    }
    this.cargar();
  }

  protected resetInf(): void {
    this.infPag.set(1);
    this.cargar();
  }

  protected resetLog(): void {
    this.logPag.set(1);
    this.cargar();
  }

  // ---- solicitudes ----
  protected setAdmin(s: Solicitud, v: boolean): void {
    this.adminAprobar.update((m) => ({ ...m, [s.requests_id]: v }));
  }

  protected aprobar(s: Solicitud): void {
    this.api
      .aprobarSolicitud(s.requests_id, { is_admin: !!this.adminAprobar()[s.requests_id] })
      .subscribe({
        next: (r) => {
          this.banner.set({ email: r.email, password: r.password, api_key: r.api_key, emailSent: r.email_sent });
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

  protected pedirAdmin(u: UsuarioAdmin, valor: boolean): void {
    this.confirmarAdmin.set({ user: u, valor });
  }

  protected confirmarAdminSi(): void {
    const pend = this.confirmarAdmin();
    if (!pend) return;
    const { user, valor } = pend;
    this.api.adminCambiarUsuario(user.users_id, { is_admin: valor }).subscribe({
      next: () => {
        this.usuarios.update((prev) => prev.map((x) => (x.users_id === user.users_id ? { ...x, is_admin: valor } : x)));
        this.confirmarAdmin.set(null);
      },
      error: (err: HttpErrorResponse) => {
        this.aviso.set(err.error?.detail ?? 'No se pudo actualizar.');
        this.confirmarAdmin.set(null);
      },
    });
  }

  protected confirmarAdminNo(): void {
    this.confirmarAdmin.set(null);
  }

  protected onBuscar(v: string): void {
    this.buscarUsuario.set(v);
    this.cargar();
  }

  // ---- crear modelo VC a mano ----
  protected toggleVC(): void {
    this.mostrandoVC.update((v) => !v);
    if (!this.mostrandoVC()) {
      this.fichPesos.set(null);
      this.fichIndex.set(null);
    }
  }

  protected setPesos(ev: Event): void {
    this.fichPesos.set((ev.target as HTMLInputElement).files?.[0] ?? null);
  }

  protected setIndex(ev: Event): void {
    this.fichIndex.set((ev.target as HTMLInputElement).files?.[0] ?? null);
  }

  protected get vcLista(): boolean {
    return this.nombreVC().trim().length > 0 && !!this.fichPesos();
  }

  protected crearVC(): void {
    if (!this.vcLista || this.creandoVC()) return;
    this.creandoVC.set(true);
    this.aviso.set(null);
    this.api
      .adminCrearModeloVC({
        nombre: this.nombreVC().trim(),
        lang: this.langVC().trim() || 'e',
        esPublico: this.publicoVC(),
        pesos: this.fichPesos()!,
        indice: this.fichIndex(),
      })
      .subscribe({
        next: () => {
          this.creandoVC.set(false);
          this.mostrandoVC.set(false);
          this.nombreVC.set('');
          this.langVC.set('e');
          this.fichPesos.set(null);
          this.fichIndex.set(null);
          this.cargar();
        },
        error: (err: HttpErrorResponse) => {
          this.aviso.set(err.error?.detail ?? 'No se pudo crear el modelo.');
          this.creandoVC.set(false);
        },
      });
  }

  // ---- utilidades ----
  protected copiar(texto: string, marca = 'texto'): void {
    void navigator.clipboard?.writeText(texto);
    this.copiado.set(marca);
    setTimeout(() => this.copiado.set(null), 1600);
  }

  protected estadoTexto(estado: string): string {
    const mapa: Record<string, string> = {
      completed: 'Listo',
      pending: 'Pendiente',
      processing: 'Procesando',
      error: 'Error',
    };
    return mapa[estado] ?? estado;
  }

  protected creado(texto?: string | null): string {
    if (!texto) return '—';
    const fecha = new Date(texto);
    const hoy = new Date();
    const ayer = new Date(hoy);
    ayer.setDate(hoy.getDate() - 1);
    const hora = fecha.toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit' });
    if (fecha.toDateString() === hoy.toDateString()) return `Hoy, ${hora}`;
    if (fecha.toDateString() === ayer.toDateString()) return `Ayer, ${hora}`;
    return fecha.toLocaleDateString('es-ES', { day: 'numeric', month: 'short' });
  }

  protected cerrarBanner(): void {
    this.banner.set(null);
  }

  protected trackInfer = (r: FilaInfer): string => r.infers_id ?? '';
  protected trackModelo = (r: FilaModelo): string => r.models_id ?? '';
  protected trackLog = (r: LogPeticion): string => r.request_id ?? '';
}
