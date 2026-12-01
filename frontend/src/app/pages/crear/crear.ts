import { ChangeDetectorRef, Component, computed, effect, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { ApiService, type Ajustes, type Modelo } from '../../core/api.service';

type Modo = 'tts' | 'vc';

const SPLIT_LABELS: Record<string, string> = {
  '': 'Sin división',
  '+p': 'Por párrafos',
  '+punc': 'Por puntuación',
  '+|': 'Por tubo',
  '+p|': 'Párrafos y tubo',
};

const SPLIT_LIST = ['', '+p', '+punc', '+|', '+p|'];

interface AudioOrigen {
  nombre: string;
  fichero: File;
  duracion: number;
  formato: string;
  kHz: number;
}

@Component({
  imports: [FormsModule, RouterLink],
  selector: 'app-crear',
  templateUrl: './crear.html',
  styleUrl: './crear.css',
})
export class Crear {
  private readonly api = inject(ApiService);
  private readonly router = inject(Router);

  protected readonly modo = signal<Modo>('tts');
  protected readonly texto = signal('');
  protected readonly generando = signal(false);
  protected readonly abiertoModelos = signal(false);
  protected readonly abiertoAjustes = signal(false);

  protected readonly modelos = this.api.modelos;
  protected readonly modelo = signal<Modelo | null>(null);
  protected readonly ultimoAudio = this.api.ultimoAudio;
  protected readonly errorApi = this.api.error;

  protected readonly velocidad = signal(1.0);
  protected readonly split = signal('+p');
  protected readonly phonemes = signal('');
  protected readonly pitch = signal(0);

  protected readonly indexRate = signal(0.76);
  protected readonly rmsMixRate = signal(1);
  protected readonly filterRadius = signal(3);

  protected readonly audioOrigen = signal<AudioOrigen | null>(null);
  protected readonly audioURL = signal<string | null>(null);

  protected readonly maxCaracteres = 1000;
  protected readonly splitList = SPLIT_LIST;

  protected readonly tts = computed(() =>
    this.modelos().filter((m) => m.model_type === 'TTS'),
  );

  protected readonly vc = computed(() =>
    this.modelos().filter((m) => m.model_type === 'VC'),
  );

  protected readonly modelosVisibles = computed(() =>
    this.modo() === 'tts' ? this.tts() : this.vc(),
  );

  protected readonly modeloActual = computed(
    () => this.modelo() ?? this.modelosVisibles()[0] ?? null,
  );

  protected readonly errorAudioLocal = signal<string | null>(null);

  protected readonly audioListo = computed(() => {
    const audio = this.ultimoAudio();
    return audio?.status === 'completed' ? audio : null;
  });

  protected readonly errorAudio = computed(() => {
    const audio = this.ultimoAudio();
    return audio?.status === 'error' ? audio : null;
  });

  protected readonly ultimoRelativo = computed(() => {
    const fin = this.ultimoAudio()?.job_end_time;
    if (!fin) return '';
    const minutos = Math.max(
      0,
      Math.round((Date.now() - new Date(fin).getTime()) / 60000),
    );
    if (minutos < 1) return 'Hace un momento';
    if (minutos === 1) return 'Hace 1 minuto';
    if (minutos < 60) return `Hace ${minutos} minutos`;
    const horas = Math.round(minutos / 60);
    return horas === 1 ? 'Hace 1 hora' : `Hace ${horas} horas`;
  });

  protected readonly tituloAudio = computed(() => {
    const audio = this.audioListo();
    if (audio) {
      return `Inferencia ${audio.infers_id.slice(0, 8)}`;
    }
    return '';
  });

  constructor() {
    if (this.api.autorizados()) {
      this.api.cargarModelos();
    }
    effect(() => {
      const audio = this.ultimoAudio();
      if (!audio) return;
      if (audio.status === 'completed' || audio.status === 'error') {
        this.generando.set(false);
      }
      if (audio.status === 'error') {
        this.errorAudioLocal.set(
          'No se pudo generar el audio. Inténtalo de nuevo.',
        );
      }
    });
    // Al entrar en la pestaña "usar", el modelo elegido puede venir de /modelos
    effect(() => {
      const pend = this.api.modeloSeleccionado();
      if (!pend) return;
      this.modo.set(pend.model_type === 'VC' ? 'vc' : 'tts');
      const visible = this.modelosVisibles().some(
        (x) => x.models_id === pend.models_id,
      );
      if (visible) {
        this.modelo.set(pend);
        queueMicrotask(() => this.api.modeloSeleccionado.set(null));
      }
    });
  }

  protected alternarModo(modo: Modo): void {
    this.modo.set(modo);
  }

  protected toggleModelos(): void {
    this.abiertoModelos.update((v) => !v);
    this.abiertoAjustes.set(false);
  }

  protected toggleAjustes(): void {
    this.abiertoAjustes.update((v) => !v);
    this.abiertoModelos.set(false);
  }

  protected elegirModelo(m: Modelo): void {
    this.modelo.set(m);
    this.abiertoModelos.set(false);
  }

  protected splitLabel(clave: string): string {
    return SPLIT_LABELS[clave] ?? clave;
  }

  protected onAudio(event: Event): void {
    const fichero = (event.target as HTMLInputElement).files?.[0];
    if (!fichero) return;

    if (this.audioURL()) {
      URL.revokeObjectURL(this.audioURL()!);
    }

    const url = URL.createObjectURL(fichero);
    const audio = new Audio();
    audio.src = url;
    audio.addEventListener('loadedmetadata', () => {
      this.audioOrigen.set({
        nombre: fichero.name,
        fichero,
        duracion: Math.round(audio.duration),
        formato: (fichero.name.split('.').pop() ?? 'wav').toUpperCase(),
        kHz: 48,
      });
      this.audioURL.set(url);
      const audioCtx = new AudioContext();
      fichero
        .arrayBuffer()
        .then((b) => audioCtx.decodeAudioData(b))
        .then((buf) => {
          this.audioOrigen.update((prev) =>
            prev ? { ...prev, kHz: Math.round(buf.sampleRate / 1000) } : prev,
          );
          return audioCtx.close();
        })
        .catch(() => void audioCtx.close());
    });
  }

  private audioOrigenElemento: HTMLAudioElement | null = null;
  private audioOrigenURL = '';

  protected reproducirOrigen(): void {
    const url = this.audioURL();
    if (!url) return;
    if (this.audioOrigenElemento && this.audioOrigenURL === url) {
      if (this.audioOrigenElemento.paused) {
        this.audioOrigenElemento.play();
      } else {
        this.audioOrigenElemento.pause();
      }
      return;
    }
    this.audioOrigenElemento?.pause();
    const elemento = new Audio(url);
    elemento.addEventListener('ended', () => {
      if (this.audioOrigenElemento === elemento) this.audioOrigenElemento = null;
    });
    elemento.play();
    this.audioOrigenElemento = elemento;
    this.audioOrigenURL = url;
  }

  protected generar(): void {
    if (this.generando()) return;

    const modelo = this.modeloActual();
    if (!modelo) return;
    this.api.ultimoAudio.set(null);
    this.generando.set(true);

    if (this.modo() === 'tts') {
      const texto = this.texto().trim();
      if (!texto) {
        this.generando.set(false);
        return;
      }
      const ajustes: Ajustes = {
        speed: this.velocidad(),
        split: this.split(),
        phonemes: this.phonemes().trim() || null,
        pitch_shift: this.pitch(),
      };
      this.api.sintetizar(texto, modelo.models_id, ajustes);
    } else {
      const origen = this.audioOrigen();
      if (!origen) {
        this.generando.set(false);
        return;
      }
      this.api.convertirVoz(origen.fichero, modelo.models_id, {
        indexRate: this.indexRate(),
        rmsMixRate: this.rmsMixRate(),
        filterRadius: this.filterRadius(),
      });
    }
    this.errorAudioLocal.set(null);
  }

  protected reproduciendoUltimo = signal(false);
  private readonly cdr = inject(ChangeDetectorRef);
  private elementoUltimo: HTMLAudioElement | null = null;
  private rafUltimo = 0;
  private segundosUltimo = 0;
  private tiempoUltimoSeg = 0;
  protected readonly progresoUltimo = signal(0);

  protected alTerminar(): void {
    this.generando.set(false);
    this.api.cargarAudios();
    if (this.audioListo()?.status === 'completed') {
      this.escuchar();
    }
  }

  protected escuchar(): void {
    const audio = this.audioListo();
    if (!audio?.file_url) return;

    if (this.elementoUltimo) {
      if (this.elementoUltimo.paused) {
        this.elementoUltimo.play();
        this.reproduciendoUltimo.set(true);
        this.rafUltimo = requestAnimationFrame(() =>
          this.latirUltimo(this.elementoUltimo!),
        );
      } else {
        this.pararBucleUltimo();
        this.elementoUltimo.pause();
        this.reproduciendoUltimo.set(false);
      }
      return;
    }

    this.audioOrigenElemento?.pause();
    const elemento = new Audio(audio.file_url);
    this.elementoUltimo = elemento;
    elemento.addEventListener('ended', () => {
      this.pararBucleUltimo();
      this.reproduciendoUltimo.set(false);
      this.progresoUltimo.set(0);
      this.elementoUltimo = null;
      this.segundosUltimo = 0;
    });
    elemento.addEventListener('loadedmetadata', () => {
      this.segundosUltimo = elemento.duration;
      this.cdr.markForCheck();
    });
    elemento.play();
    this.reproduciendoUltimo.set(true);
    this.rafUltimo = requestAnimationFrame(() => this.latirUltimo(elemento));
  }

  private latirUltimo(elemento: HTMLAudioElement): void {
    if (this.elementoUltimo !== elemento || elemento.ended || elemento.paused) {
      return;
    }
    this.progresoUltimo.set(
      this.segundosUltimo ? (elemento.currentTime / this.segundosUltimo) * 100 : 0,
    );
    this.tiempoUltimoSeg = elemento.currentTime;
    this.cdr.markForCheck();
    this.rafUltimo = requestAnimationFrame(() => this.latirUltimo(elemento));
  }

  private pararBucleUltimo(): void {
    if (this.rafUltimo) {
      cancelAnimationFrame(this.rafUltimo);
      this.rafUltimo = 0;
    }
  }

  protected pctUltimo(): number {
    return this.progresoUltimo();
  }

  protected tiempoUltimo(): string {
    return this.fmt(Math.floor(this.tiempoUltimoSeg));
  }

  protected duracionUltimo(): string {
    return this.fmt(Math.round(this.segundosUltimo));
  }

  private fmt(segundos: number): string {
    const m = String(Math.floor(segundos / 60)).padStart(2, '0');
    const s = String(segundos % 60).padStart(2, '0');
    return `${m}:${s}`;
  }

  protected descargar(): void {
    const audio = this.audioListo();
    if (audio) {
      this.api.descargar(
        audio.infers_id,
        `vozlab-${audio.infers_id.slice(0, 8)}`,
      );
    }
  }

  protected irAudios(): void {
    this.router.navigate(['/audios']);
  }
}
