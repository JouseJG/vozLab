import {
  ChangeDetectorRef,
  Component,
  computed,
  inject,
  signal,
  TemplateRef,
  viewChild,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { ApiService, type InferResponse } from '../../core/api.service';
import { Columna, TablaComponent } from '../../shared/tabla/tabla';

@Component({
  imports: [FormsModule, RouterLink, TablaComponent],
  selector: 'app-audios',
  templateUrl: './audios.html',
  styleUrl: './audios.css',
})
export class Audios {
  private readonly api = inject(ApiService);
  private readonly cdr = inject(ChangeDetectorRef);

  protected readonly busqueda = signal('');
  protected readonly tipo = signal('');
  protected readonly orden = signal<'asc' | 'desc'>('desc');
  protected readonly pagina = signal(1);
  protected readonly limite = 12;

  protected readonly cargando = signal(false);
  protected readonly items = signal<InferResponse[]>([]);
  protected readonly total = signal(0);
  protected readonly paginas = signal(1);
  protected readonly duraciones = signal<Record<string, string>>({});
  protected readonly progreso = signal<Record<string, number>>({});
  protected readonly segundos = signal<Record<string, number>>({});

  protected readonly tplAudio = viewChild<TemplateRef<{ $implicit: InferResponse }>>('tplAudio');
  protected readonly tplTipo = viewChild<TemplateRef<{ $implicit: InferResponse }>>('tplTipo');
  protected readonly tplModelo = viewChild<TemplateRef<{ $implicit: InferResponse }>>('tplModelo');
  protected readonly tplDuracion = viewChild<TemplateRef<{ $implicit: InferResponse }>>('tplDuracion');
  protected readonly tplCreado = viewChild<TemplateRef<{ $implicit: InferResponse }>>('tplCreado');

  protected readonly columnas = computed<Columna<InferResponse>[]>(() => [
    {
      clave: 'audio',
      etiqueta: 'Audio',
      clase: 'audio',
      reproducir: true,
      celda: this.tplAudio()!,
    },
    { clave: 'tipo', etiqueta: 'Tipo', clase: 'tiny', celda: this.tplTipo()! },
    {
      clave: 'modelo',
      etiqueta: 'Modelo',
      clase: 'medio',
      celda: this.tplModelo()!,
    },
    {
      clave: 'duracion',
      etiqueta: 'Duración',
      clase: 'tiny',
      celda: this.tplDuracion()!,
    },
    {
      clave: 'creado',
      etiqueta: 'Creado',
      clase: 'tiny',
      celda: this.tplCreado()!,
    },
  ]);

  constructor() {
    this.cargar();
  }

  protected readonly trackPorId = (audio: InferResponse): string =>
    audio.infers_id;

  protected readonly estaSonando = (audio: InferResponse): boolean =>
    this.idReproduciendo() === audio.infers_id;

  protected cargar(): void {
    this.cargando.set(true);
    this.api
      .listarAudios({
        pagina: this.pagina(),
        limite: this.limite,
        tipo: this.tipo() || null,
        orden: this.orden(),
        busqueda: this.busqueda().trim() || undefined,
      })
      .subscribe({
        next: (res) => {
          const filtrado = res.items;
          this.items.set(filtrado);
          this.total.set(res.total);
          this.paginas.set(res.pages);
          this.cargando.set(false);
          for (const item of filtrado) {
            this.medirDuracion(item);
          }
        },
        error: () => {
          this.items.set([]);
          this.cargando.set(false);
        },
      });
  }

  private medirDuracion(audio: InferResponse): void {
    if (!audio.file_url || this.duraciones()[audio.infers_id]) return;
    const sondeo = new Audio();
    sondeo.preload = 'metadata';
    sondeo.src = audio.file_url;
    sondeo.addEventListener('loadedmetadata', () => {
      const total = Math.round(sondeo.duration);
      if (Number.isFinite(total)) {
        this.duraciones.update((prev) => ({
          ...prev,
          [audio.infers_id]: this.formatear(total),
        }));
        this.segundos.update((prev) => ({ ...prev, [audio.infers_id]: total }));
      }
    });
  }

  protected duracion(audio: InferResponse): string {
    return this.duraciones()[audio.infers_id] ?? '—';
  }

  private audioActual: HTMLAudioElement | null = null;
  private idActual: string | null = null;
  private raf = 0;

  protected idReproduciendo = signal<string | null>(null);

  protected reproducir(audio: InferResponse): void {
    if (this.idActual === audio.infers_id && this.audioActual) {
      if (this.audioActual.paused) {
        this.reanudar(audio);
      } else {
        this.pararBucle();
        this.audioActual.pause();
        this.idReproduciendo.set(null);
      }
      return;
    }

    const lanzar = (url: string) => this.iniciar(audio, url);

    if (audio.status !== 'completed' || !audio.file_url) {
      this.api.getInferencia(audio.infers_id).subscribe((fresca) => {
        this.items.update((prev) =>
          prev.map((i) => (i.infers_id === fresca.infers_id ? fresca : i)),
        );
        if (fresca.file_url) {
          lanzar(fresca.file_url);
        }
      });
      return;
    }
    lanzar(audio.file_url);
  }

  private audioBlobUrl: string | null = null;

  private async iniciar(audio: InferResponse, url: string): Promise<void> {
    const anterior = this.idActual;
    if (anterior) {
      this.progreso.update((prev) => ({ ...prev, [anterior]: 0 }));
    }
    this.pararBucle();
    this.audioActual?.pause();

    try {
      const response = await fetch(url, { cache: 'no-store' });
      if (!response.ok) {
        throw new Error(`Audio HTTP ${response.status}`);
      }

      const contentType = response.headers.get('content-type')?.toLowerCase() ?? '';
      const blob = await response.blob();
      if (blob.size === 0) {
        throw new Error('El archivo de audio está vacío');
      }
      if (contentType && !contentType.includes('audio/') && !contentType.includes('application/octet-stream')) {
        throw new Error(`Respuesta no válida: ${contentType}`);
      }

      if (this.audioBlobUrl) {
        URL.revokeObjectURL(this.audioBlobUrl);
      }
      const blobUrl = URL.createObjectURL(blob);
      this.audioBlobUrl = blobUrl;

      const elemento = new Audio(blobUrl);
      elemento.addEventListener('ended', () => {
        this.pararBucle();
        this.progreso.update((prev) => ({ ...prev, [audio.infers_id]: 0 }));
        if (this.audioActual === elemento) {
          this.audioActual = null;
          this.idActual = null;
          this.idReproduciendo.set(null);
        }
        if (this.audioBlobUrl === blobUrl) {
          URL.revokeObjectURL(blobUrl);
          this.audioBlobUrl = null;
        }
      });
      elemento.addEventListener('error', () => {
        this.idReproduciendo.set(null);
      });

      await elemento.play();
      this.audioActual = elemento;
      this.idActual = audio.infers_id;
      this.idReproduciendo.set(audio.infers_id);
      this.raf = requestAnimationFrame(() => this.latir(audio, elemento));
    } catch (error) {
      console.error('No se pudo reproducir el audio:', error);
      this.idReproduciendo.set(null);
    }
  }

  private reanudar(audio: InferResponse): void {
    const elemento = this.audioActual!;
    this.pararBucle();
    elemento.play();
    this.idReproduciendo.set(audio.infers_id);
    this.raf = requestAnimationFrame(() => this.latir(audio, elemento));
  }

  private latir(audio: InferResponse, elemento: HTMLAudioElement): void {
    if (this.audioActual !== elemento || elemento.ended || elemento.paused) {
      return;
    }
    this.progreso.update((prev) => ({
      ...prev,
      [audio.infers_id]: elemento.currentTime,
    }));
    this.cdr.markForCheck();
    this.raf = requestAnimationFrame(() => this.latir(audio, elemento));
  }

  private pararBucle(): void {
    if (this.raf) {
      cancelAnimationFrame(this.raf);
      this.raf = 0;
    }
  }

  protected cambiarPagina(direccion: -1 | 1): void {
    const destino = this.pagina() + direccion;
    if (destino < 1 || destino > this.paginas()) return;
    this.pagina.set(destino);
    this.cargar();
  }

  protected nombre(audio: InferResponse): string {
    const texto = (audio.text ?? '').trim();
    return texto.length > 48 ? `${texto.slice(0, 48)}…` : texto;
  }

  protected pct(audio: InferResponse): number {
    const seg = this.segundos()[audio.infers_id];
    if (!seg) return 0;
    return Math.min(100, (this.progreso()[audio.infers_id] ?? 0) / seg * 100);
  }

  protected tiempoActual(audio: InferResponse): string {
    const segundos = Math.floor(this.progreso()[audio.infers_id] ?? 0);
    return this.formatear(segundos);
  }

  protected modelo(audio: InferResponse): string {
    return audio.model_name ?? '—';
  }

  protected creado(texto?: string): string {
    if (!texto) return '—';
    const fecha = new Date(texto);
    const hoy = new Date();
    const ayer = new Date(hoy);
    ayer.setDate(hoy.getDate() - 1);
    const hora = fecha.toLocaleTimeString('es-ES', {
      hour: '2-digit',
      minute: '2-digit',
    });
    if (fecha.toDateString() === hoy.toDateString()) return `Hoy, ${hora}`;
    if (fecha.toDateString() === ayer.toDateString()) return `Ayer, ${hora}`;
    return fecha.toLocaleDateString('es-ES', {
      day: 'numeric',
      month: 'short',
    });
  }

  protected descargar(audio: InferResponse): void {
    this.api.descargar(
      audio.infers_id,
      `vozlab-${audio.infers_id.slice(0, 8)}`,
    );
  }

  private formatear(segundos: number): string {
    const m = String(Math.floor(segundos / 60)).padStart(2, '0');
    const s = String(segundos % 60).padStart(2, '0');
    return `${m}:${s}`;
  }
}
