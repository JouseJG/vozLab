import {
  HttpClient,
  HttpErrorResponse,
  HttpHandlerFn,
  HttpEvent,
  HttpParams,
  HttpRequest,
} from '@angular/common/http';
import { Injectable, computed, effect, inject, signal } from '@angular/core';
import { Observable, tap, throwError } from 'rxjs';

const CLAVE = 'vozlab.api_key';

const CLAVE_DESARROLLO = 'a8bd7d828b2c4a996fde2c7ab214e6d2f1f11c0d';

export function apiKey(): string | null {
  return localStorage.getItem(CLAVE) ?? CLAVE_DESARROLLO;
}

export function setApiKey(valor: string): void {
  localStorage.setItem(CLAVE, valor.trim());
}

export function borrarApiKey(): void {
  localStorage.removeItem(CLAVE);
}

export class ApiKeyError extends Error {
  constructor(readonly status: number, message: string) {
    super(message);
  }
}

export function apiKeyInterceptor(
  req: HttpRequest<unknown>,
  next: HttpHandlerFn,
): Observable<HttpEvent<unknown>> {
  const clave = apiKey();
  if (!clave) {
    return throwError(
      () => new ApiKeyError(401, 'Falta la API key. Añádela en Mi cuenta.'),
    );
  }
  return next(req.clone({ setHeaders: { 'x-api-key': clave } })).pipe(
    tap({
      error: (err) => {
        if (err instanceof HttpErrorResponse && err.status === 403) {
          borrarApiKey();
          window.dispatchEvent(new CustomEvent('vozlab:unauthorized'));
        }
      },
    }),
  );
}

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

@Injectable({ providedIn: 'root' })
export class ApiService {
  private readonly base = '/api';
  private readonly http = inject(HttpClient);
  private _pendiente: string | null = null;

  readonly autorizados = signal(false);
  readonly modelos = signal<Modelo[]>([]);
  readonly historial = signal<InferResponse[]>([]);
  readonly ultimoAudio = signal<InferResponse | null>(null);
  readonly error = signal<string | null>(null);
  readonly modeloSeleccionado = signal<Modelo | null>(null);
  readonly entreno = signal<EntrenoResponse | null>(null);

  readonly tieneClave = computed(() => !!apiKey());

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
    window.addEventListener('vozlab:unauthorized', () => {
      this.autorizados.set(false);
    });
    if (apiKey()) {
      this.probar(apiKey()!);
    }
  }

  probar(clave: string): void {
    setApiKey(clave);
    this.http
      .get<{ items: unknown[] }>(`${this.base}/models`, {
        params: { limit: '1' },
      })
      .subscribe({
        next: () => {
          this.autorizados.set(true);
          this.error.set(null);
          this.cargarModelos();
          this.cargarAudios();
        },
        error: (err: HttpErrorResponse) => {
          if (err.status === 403) {
            this.error.set('API Key no válida.');
          } else {
            this.error.set('No se pudo conectar con la API.');
          }
        },
      });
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

  private mensajeError(err: HttpErrorResponse): string {
    if (err.status === 401 || err.status === 403) {
      return 'API Key no válida o sin permisos.';
    }
    const detalle = err.error?.detail ?? err.error?.message;
    return typeof detalle === 'string'
      ? detalle
      : 'Error de conexión con la API.';
  }
}
