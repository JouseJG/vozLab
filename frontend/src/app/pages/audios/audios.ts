import {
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

  protected cargar(): void {
    this.cargando.set(true);
    this.api
      .listarAudios({
        pagina: this.pagina(),
        limite: this.limite,
        tipo: this.tipo() || null,
        orden: this.orden(),
      })
      .subscribe({
        next: (res) => {
          const b = this.busqueda().trim().toLowerCase();
          const filtrado = b
            ? res.items.filter((i) =>
                i.infers_id.toLowerCase().includes(b) ||
                i.infer_type.toLowerCase().includes(b),
              )
            : res.items;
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
      }
    });
  }

  protected duracion(audio: InferResponse): string {
    return this.duraciones()[audio.infers_id] ?? '—';
  }

  protected reproducir(audio: InferResponse): void {
    if (audio.status !== 'completed') {
      this.api.getInferencia(audio.infers_id).subscribe((fresca) => {
        if (fresca.file_url) {
          new Audio(fresca.file_url).play();
          this.items.update((prev) =>
            prev.map((i) => (i.infers_id === fresca.infers_id ? fresca : i)),
          );
        }
      });
      return;
    }
    if (audio.file_url) {
      new Audio(audio.file_url).play();
    }
  }

  protected cambiarPagina(direccion: -1 | 1): void {
    const destino = this.pagina() + direccion;
    if (destino < 1 || destino > this.paginas()) return;
    this.pagina.set(destino);
    this.cargar();
  }

  protected nombre(audio: InferResponse): string {
    return audio.infer_type === 'TTS'
      ? `Inferencia ${audio.infers_id.slice(0, 8)}`
      : `Conversión ${audio.infers_id.slice(0, 8)}`;
  }

  protected modelo(audio: InferResponse): string {
    const disponibles = this.api
      .modelos()
      .filter((m) => m.model_type === audio.infer_type);
    return disponibles[0]?.name ?? 'Kokoro';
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
