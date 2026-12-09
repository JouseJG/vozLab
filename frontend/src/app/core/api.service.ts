import {
  HttpClient,
  HttpErrorResponse,
  HttpParams,
} from '@angular/common/http';
import { Injectable, effect, inject, signal } from '@angular/core';

export interface Modelo {
  models_id: string;
  name: string;
  model_type: 'TTS' | 'VC';
  is_public: boolean;
  lang: string;
  status: 'pending' | 'processing' | 'completed' | 'error';
}

export interface InferResponse {
  infers_id: string;
  infer_type: string;
  status: string;
  text?: string | null;
  model_name?: string | null;
  file_url?: string | null;
  job_start_time?: string;
  job_end_time?: string;
}

export interface ListaAudiosFiltros {
  pagina: number;
  limite: number;
  tipo: string | null;
  estado: string | null;
  orden: 'asc' | 'desc';
  busqueda?: string;
}

export interface ListaAudiosResponse {
  page: number;
  limit: number;
  total: number;
  pages: number;
  items: InferResponse[];
}

export interface ListaModelosFiltros {
  pagina: number;
  limite: number;
  tipo: string | null;
  estado: string | null;
  busqueda?: string;
  orden?: 'asc' | 'desc';
}

export interface ListaModelosResponse {
  page: number;
  limit: number;
  total: number;
  pages: number;
  items: Modelo[];
}

export interface Ajustes {
  speed: number;
  split: string;
  phonemes: string | null;
  pitch_shift: number;
}

export interface AjustesVC {
  indexRate: number;
  rmsMixRate: number;
  filterRadius: number;
}

export interface EntrenoResponse {
  models_id: string;
  trains_id: string;
  status: string;
  job_start_time?: string;
}

export interface ApiKeyMeta {
  key_id: string;
  name: string;
  key_prefix: string;
  created_at: string | null;
}

export interface UsuarioAdmin {
  users_id: string;
  email: string;
  name: string;
  is_admin: boolean;
  is_active: boolean;
  created_at: string | null;
  updated_at: string | null;
}

export interface Solicitud {
  requests_id: string;
  email: string;
  name: string;
  message: string | null;
  status: string;
  created_at: string | null;
  updated_at: string | null;
}

export interface LogPeticion {
  request_id: string;
  email: string | null;
  method: string;
  endpoint: string;
  http_code: number;
  response_time: number;
  created_at: string | null;
}

export interface Pagina<T> {
  page: number;
  limit: number;
  total: number;
  pages: number;
  items: T[];
}

@Injectable({ providedIn: 'root' })
export class ApiService {
  private readonly base = '/api';
  private readonly http = inject(HttpClient);
  private _pendiente: string | null = null;

  readonly modelos = signal<Modelo[]>([]);
  readonly historial = signal<InferResponse[]>([]);
  readonly ultimoAudio = signal<InferResponse | null>(null);
  readonly error = signal<string | null>(null);
  readonly modeloSeleccionado = signal<Modelo | null>(null);
  readonly entreno = signal<EntrenoResponse | null>(null);

  constructor() {
    effect(() => {
      if (!this._pendiente) return;
      const encontrado = this.modelos().find(
        (m) => m.models_id === this._pendiente,
      );
      if (encontrado) {
        this.modeloSeleccionado.set(encontrado);
      }
    });
  }

  /** Carga los datos iniciales tras validar la sesion. */
  cargarDatos(): void {
    this.modelos.set([]);
    this.error.set(null);
    this.cargarModelos();
    this.cargarAudios();
  }

  cargarModelos(): void {
    this.http
      .get<{ items: Modelo[] }>(`${this.base}/models`, {
        params: { status: 'completed', limit: '100' },
      })
      .subscribe({
        next: (res) => {
          const nuevos = res.items ?? [];
          this.modelos.update((prev) => {
            const unidos = [...prev];
            for (const m of nuevos) {
              if (!unidos.some((x) => x.models_id === m.models_id)) {
                unidos.push(m);
              }
            }
            return unidos;
          });
        },
        error: () => {},
      });
  }

  cargarAudios(): void {
    this.listarAudios({ limite: 50 }).subscribe({
      next: (res) => {
        const items = res.items ?? [];
        this.historial.set(items);
        const completado = items.find((i) => i.status === 'completed');
        if (completado && !this.ultimoAudio()) {
          this.ultimoAudio.set(completado);
        }
      },
      error: () => this.historial.set([]),
    });
  }

  listarAudios(filtros: Partial<ListaAudiosFiltros> = {}) {
    const params: Record<string, string> = {
      page: String(filtros.pagina ?? 1),
      limit: String(filtros.limite ?? 20),
      sort: filtros.orden ?? 'desc',
    };
    if (filtros.tipo) params['type'] = filtros.tipo;
    if (filtros.estado) params['status'] = filtros.estado;
    if (filtros.busqueda) params['search'] = filtros.busqueda;
    return this.http.get<ListaAudiosResponse>(`${this.base}/inference`, {
      params,
    });
  }

  listarModelos(filtros: Partial<ListaModelosFiltros> = {}) {
    const params: Record<string, string> = {
      page: String(filtros.pagina ?? 1),
      limit: String(filtros.limite ?? 20),
      sort: filtros.orden ?? 'asc',
    };
    if (filtros.tipo) params['type'] = filtros.tipo;
    if (filtros.estado) params['status'] = filtros.estado;
    if (filtros.busqueda) params['search'] = filtros.busqueda;
    return this.http.get<ListaModelosResponse>(`${this.base}/models`, {
      params,
    });
  }

  usarModelo(m: Modelo): void {
    const enLista = this.modelos().find((x) => x.models_id === m.models_id);
    if (enLista) {
      this.modeloSeleccionado.set(enLista);
    } else {
      this._pendiente = m.models_id;
      this.cargarModelos();
    }
  }

  getInferencia(id: string) {
    return this.http.get<InferResponse>(`${this.base}/inference/${id}`);
  }

  getModelo(id: string) {
    return this.http.get<Modelo>(`${this.base}/models/${id}`);
  }

  sintetizar(text: string, modelId: string, ajustes: Ajustes): void {
    this.error.set(null);
    this.http
      .post<InferResponse>(`${this.base}/inference_tts`, {
        text,
        model_id: modelId,
        ...ajustes,
      })
      .subscribe({
        next: (res) => this.poll(res.infers_id),
        error: (err) => this.error.set(this.mensajeError(err)),
      });
  }

  convertirVoz(
    fichero: File,
    modelId: string,
    ajustes: AjustesVC,
  ): void {
    this.error.set(null);
    const datos = new FormData();
    datos.append('audioInfer', fichero, fichero.name);
    const params = new HttpParams()
      .set('modelId', modelId)
      .set('indexRate', String(ajustes.indexRate))
      .set('rmsMixRate', String(ajustes.rmsMixRate))
      .set('filterRadius', String(ajustes.filterRadius));
    this.http
      .post<InferResponse>(`${this.base}/inference_vc`, datos, { params })
      .subscribe({
        next: (res) => this.poll(res.infers_id),
        error: (err) => this.error.set(this.mensajeError(err)),
      });
  }

  entrenarVoz(opciones: {
    nombre: string;
    ficheros: File[];
    initVoice: string;
    steps: number;
    adv: boolean;
  }): void {
    const datos = new FormData();
    for (const f of opciones.ficheros) {
      datos.append('dataset', f, f.name);
    }
    const params = new HttpParams()
      .set('name', opciones.nombre)
      .set('initVoice', opciones.initVoice)
      .set('steps', String(opciones.steps))
      .set('adv', String(opciones.adv));
    this.http
      .post<EntrenoResponse>(`${this.base}/train_voice`, datos, { params })
      .subscribe({
        next: (res) => this.seguirEntreno(res),
        error: (err) => this.error.set(this.mensajeError(err)),
      });
  }

  entrenarIdioma(opciones: {
    nombre: string;
    lang: string;
    langName: string;
    wavs: File[];
    transcripciones: File;
  }): void {
    const datos = new FormData();
    for (const f of opciones.wavs) {
      datos.append('dataset', f, f.name);
    }
    datos.append('textFile', opciones.transcripciones, opciones.transcripciones.name);
    const params = new HttpParams()
      .set('name', opciones.nombre)
      .set('lang', opciones.lang)
      .set('langName', opciones.langName);
    this.http
      .post<EntrenoResponse>(`${this.base}/train_language`, datos, { params })
      .subscribe({
        next: (res) => this.seguirEntreno(res),
        error: (err) => this.error.set(this.mensajeError(err)),
      });
  }

  entrenarVC(opciones: {
    nombre: string;
    ficheros: File[];
    epochs: number;
    batchSize: number;
    sampleRate: string;
  }): void {
    const datos = new FormData();
    for (const f of opciones.ficheros) {
      datos.append('dataset', f, f.name);
    }
    const params = new HttpParams()
      .set('name', opciones.nombre)
      .set('epochs', String(opciones.epochs))
      .set('batchSize', String(opciones.batchSize))
      .set('sampleRate', opciones.sampleRate);
    this.http
      .post<EntrenoResponse>(`${this.base}/train_vc`, datos, { params })
      .subscribe({
        next: (res) => this.seguirEntreno(res),
        error: (err) => this.error.set(this.mensajeError(err)),
      });
  }

  private seguirEntreno(res: EntrenoResponse): void {
    this.entreno.set(res);
    this.pollEntreno(res.models_id);
  }

  private pollEntreno(modelsId: string, intento = 0): void {
    if (intento > 2000) return;
    setTimeout(() => {
      this.getModelo(modelsId).subscribe({
        next: (modelo) => {
          if (modelo.status === 'completed') {
            this.modelos.update((prev) => [modelo, ...prev]);
            this.entreno.update((e) => (e ? { ...e, status: 'completed' } : e));
          } else if (modelo.status === 'error') {
            this.entreno.update((e) => (e ? { ...e, status: 'error' } : e));
          } else {
            this.entreno.update((e) =>
              e ? { ...e, status: modelo.status } : e,
            );
            this.pollEntreno(modelsId, intento + 1);
          }
        },
        error: () => this.pollEntreno(modelsId, intento + 1),
      });
    }, 3000);
  }

  private poll(infersId: string, intento = 0): void {
    if (intento > 80) {
      this.error.set('La síntesis ha tardado demasiado.');
      return;
    }
    this.getInferencia(infersId).subscribe({
      next: (infer) => {
        if (infer.status === 'completed' || infer.status === 'error') {
          this.ultimoAudio.set(infer);
          if (infer.status === 'completed') {
            this.cargarAudios();
          }
        } else {
          setTimeout(() => this.poll(infersId, intento + 1), 1500);
        }
      },
      error: (err) => this.error.set(this.mensajeError(err)),
    });
  }

  descargar(id: string, nombre: string): void {
    this.getInferencia(id).subscribe({
      next: (infer) => {
        if (!infer.file_url) return;
        this.http
          .get(infer.file_url, { responseType: 'blob' })
          .subscribe((blob) => {
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `${nombre}.wav`;
            a.click();
            URL.revokeObjectURL(url);
          });
      },
    });
  }

  // --- Claves API propias (usuario autenticado) ---
  misClaves() {
    return this.http.get<{ items: ApiKeyMeta[] }>(`${this.base}/me/keys`);
  }

  crearClave(name: string) {
    return this.http.post<{ key_id: string; name: string; api_key: string }>(
      `${this.base}/me/keys`,
      { name },
    );
  }

  revocarClave(keyId: string) {
    return this.http.delete<{ mensaje: string }>(`${this.base}/me/keys/${keyId}`);
  }

  cambiarContrasena(actual: string, nueva: string) {
    return this.http.post<{ mensaje: string }>(`${this.base}/auth/password`, {
      current_password: actual,
      new_password: nueva,
    });
  }

  // --- Solicitud de cuenta (publico) ---
  solicitarCuenta(email: string, name: string, message?: string) {
    return this.http.post<{ status: string; mensaje: string }>(
      `${this.base}/auth/request`,
      { email, name, message: message || null },
    );
  }

  // --- Panel de administracion ---
  adminSolicitudes(page = 1, status = 'pending', limit = 12) {
    return this.http.get<Pagina<Solicitud>>(`${this.base}/admin/requests`, {
      params: { page: String(page), status, limit: String(limit) },
    });
  }

  aprobarSolicitud(id: string, cuerpo: { password?: string; is_admin?: boolean }) {
    return this.http.post<{
      users_id: string;
      email: string;
      name: string;
      password: string;
      api_key: string;
      email_sent: boolean;
    }>(`${this.base}/admin/requests/${id}/approve`, cuerpo);
  }

  rechazarSolicitud(id: string) {
    return this.http.post<{ mensaje: string }>(
      `${this.base}/admin/requests/${id}/reject`,
      {},
    );
  }

  adminUsuarios(page = 1, search?: string, limit = 12) {
    const params: Record<string, string> = { page: String(page), limit: String(limit) };
    if (search) params['search'] = search;
    return this.http.get<Pagina<UsuarioAdmin>>(`${this.base}/admin/users`, {
      params,
    });
  }

  adminCambiarUsuario(id: string, cambios: { is_admin?: boolean; is_active?: boolean }) {
    return this.http.patch<UsuarioAdmin>(`${this.base}/admin/users/${id}`, cambios);
  }

  adminCrearModeloVC(datos: {
    nombre: string;
    lang: string;
    esPublico: boolean;
    pesos: File;
    indice?: File | null;
  }) {
    const fd = new FormData();
    fd.append('name', datos.nombre);
    fd.append('lang', datos.lang);
    fd.append('is_public', String(datos.esPublico));
    fd.append('model', datos.pesos, datos.pesos.name);
    if (datos.indice) fd.append('index', datos.indice, datos.indice.name);
    return this.http.post<Modelo>(`${this.base}/admin/models`, fd);
  }

  adminCrearClave(id: string, name: string) {
    return this.http.post<{ key_id: string; api_key: string }>(
      `${this.base}/admin/users/${id}/keys`,
      { name },
    );
  }

  adminInferencias(
    page = 1,
    filtros: {
      status?: string | null;
      type?: string | null;
      owner?: string | null;
      dateFrom?: string | null;
      dateTo?: string | null;
      limit?: number;
    } = {},
  ) {
    const params: Record<string, string> = { page: String(page) };
    if (filtros.status) params['status'] = filtros.status;
    if (filtros.type) params['type'] = filtros.type;
    if (filtros.owner) params['owner'] = filtros.owner;
    if (filtros.dateFrom) params['dateFrom'] = filtros.dateFrom;
    if (filtros.dateTo) params['dateTo'] = filtros.dateTo;
    if (filtros.limit) params['limit'] = String(filtros.limit);
    return this.http.get<Pagina<InferResponse & { owner_email?: string }>>(
      `${this.base}/admin/inference`,
      { params },
    );
  }

  adminModelos(
    page = 1,
    filtros: { status?: string | null; type?: string | null; limit?: number } = {},
  ) {
    const params: Record<string, string> = { page: String(page) };
    if (filtros.status) params['status'] = filtros.status;
    if (filtros.type) params['type'] = filtros.type;
    if (filtros.limit) params['limit'] = String(filtros.limit);
    return this.http.get<Pagina<Modelo & { owner_email?: string }>>(
      `${this.base}/admin/models`,
      { params },
    );
  }

  adminLogs(
    page = 1,
    filtros: { search?: string | null; email?: string | null; code?: number | null; limit?: number } = {},
  ) {
    const params: Record<string, string> = { page: String(page) };
    if (filtros.search) params['search'] = filtros.search;
    if (filtros.email) params['email'] = filtros.email;
    if (filtros.code != null && !Number.isNaN(filtros.code)) params['code'] = String(filtros.code);
    if (filtros.limit) params['limit'] = String(filtros.limit);
    return this.http.get<Pagina<LogPeticion>>(`${this.base}/admin/logs`, {
      params,
    });
  }

  private mensajeError(err: HttpErrorResponse): string {
    if (err.status === 401 || err.status === 403) {
      return 'No autorizado. Vuelve a iniciar sesión o te faltan permisos.';
    }
    const detalle = err.error?.detail ?? err.error?.message;
    return typeof detalle === 'string'
      ? detalle
      : 'Error de conexión con la API.';
  }
}
