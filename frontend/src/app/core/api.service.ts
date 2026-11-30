import { HttpClient } from '@angular/common/http';
import { Injectable, signal } from '@angular/core';

export interface Modelo {
  models_id: string;
  name: string;
  model_type: 'TTS' | 'VC';
  lang: string;
  status: 'pending' | 'processing' | 'completed' | 'error';
}

export interface Ajustes {
  speed: number;
  split: string;
  phonemes: string | null;
  pitch_shift: number;
}

export interface InferResponse {
  infers_id: string;
  infer_type: string;
  status: string;
  file_url?: string | null;
  job_start_time?: string;
  job_end_time?: string;
}

@Injectable({ providedIn: 'root' })
export class ApiService {
  private readonly base = '/api';

  modelos = signal<Modelo[]>([]);
  ultimoAudio = signal<InferResponse | null>(null);

  constructor(private readonly http: HttpClient) {}

  cargarModelos(): void {
    this.http
      .get<{ items: Modelo[] }>(`${this.base}/models`, {
        params: { type: 'TTS', status: 'completed', limit: '100' },
      })
      .subscribe({
        next: (res) => this.modelos.set(res.items),
        error: () => this.modelos.set([]),
      });
  }

  sintetizar(
    text: string,
    modelId: string,
    ajustes: Ajustes,
  ): void {
    this.http
      .post<InferResponse>(`${this.base}/inference_tts`, {
        text,
        model_id: modelId,
        ...ajustes,
      })
      .subscribe({
        next: (res) => this.poll(res.infers_id),
        error: () => this.ultimoAudio.set(null),
      });
  }

  private poll(infersId: string, intento = 0): void {
    if (intento > 60) return;
    this.http
      .get<InferResponse>(`${this.base}/inference/${infersId}`)
      .subscribe({
        next: (infer) => {
          if (infer.status === 'completed' || infer.status === 'error') {
            this.ultimoAudio.set(infer);
          } else {
            setTimeout(() => this.poll(infersId, intento + 1), 1500);
          }
        },
        error: () => {},
      });
  }

  descargar(id: string, nombre: string): void {
    this.http
      .get<InferResponse>(`${this.base}/inference/${id}`)
      .subscribe({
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
}
