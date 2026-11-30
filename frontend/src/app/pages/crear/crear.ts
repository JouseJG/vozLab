import { Component, DestroyRef, computed, effect, inject, signal } from '@angular/core';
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
    });
  }

  protected reproducirOrigen(): void {
    const url = this.audioURL();
    if (url) new Audio(url).play();
  }

  protected generar(): void {
    if (this.generando()) return;

    if (this.modo() === 'tts') {
      const modelo = this.modeloActual();
      const texto = this.texto().trim();
      if (!modelo || !texto) return;

      const ajustes: Ajustes = {
        speed: this.velocidad(),
        split: this.split(),
        phonemes: this.phonemes().trim() || null,
        pitch_shift: this.pitch(),
      };
      this.generando.set(true);
      this.api.sintetizar(texto, modelo.models_id, ajustes);
      setTimeout(() => this.generando.set(false), 60000);
    }
  }

  protected escuchar(): void {
    document.getElementById('ultimo-audio')?.querySelector('audio')?.play();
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
