import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { ApiService } from '../../../core/api.service';

type Modo = 'voz' | 'idioma' | 'vc';

@Component({
  imports: [FormsModule, RouterLink],
  selector: 'app-entrenar',
  templateUrl: './entrenar.html',
  styleUrl: './entrenar.css',
})
export class Entrenar {
  private readonly api = inject(ApiService);
  private readonly router = inject(Router);

  protected readonly modo = signal<Modo>('voz');
  protected readonly nombre = signal('');
  protected readonly modeloBase = signal('');
  protected readonly idioma = signal('');
  protected readonly ajustesAbiertos = signal(false);
  protected readonly pasos = signal(4000);
  protected readonly audio = signal<{ nombre: string; archivos: number; minutos: number } | null>(null);
  protected readonly transcripciones = signal<{ nombre: string; lineas: number } | null>(null);
  protected readonly glues = signal<{ nombre: string; archivos: number } | null>(null);

  protected readonly ayuda: Record<Modo, [string, string]> = {
    voz: [
      'Sube WAVs limpios de una sola persona (1-10 s por clip, ~20 min en total).',
      'El modelo base es la voz stock (init-voice) sobre la que se hace el finetune.',
    ],
    idioma: [
      'Sube WAVs mono 24 kHz 16-bit de 2-30 s con su transcripción alineada.',
      'El corpus recomendado es de 5-20 h del idioma nativo.',
    ],
    vc: [
      'Sube un ZIP o WAVs limpios de una sola voz, sin música de fondo.',
      'Este entrenamiento no necesita transcripciones.',
    ],
  };

  protected readonly idiomas = [
    { codigo: 'de', nombre: 'Alemán' },
    { codigo: 'b', nombre: 'Catalán' },
    { codigo: 'z', nombre: 'Chino mandarín' },
    { codigo: 'e', nombre: 'Español' },
    { codigo: 'f', nombre: 'Francés' },
    { codigo: 'h', nombre: 'Hindi' },
    { codigo: 'i', nombre: 'Italiano' },
    { codigo: 'j', nombre: 'Japonés' },
    { codigo: 'k', nombre: 'Coreano' },
    { codigo: 'o', nombre: 'Polaco' },
    { codigo: 'p', nombre: 'Portugués' },
    { codigo: 'r', nombre: 'Ruso' },
    { codigo: 't', nombre: 'Turco' },
  ];

  protected readonly modelosTTS = computed(() =>
    this.api.modelos().filter((m) => m.model_type === 'TTS'),
  );

  protected readonly modelosVC = computed(() =>
    this.api.modelos().filter((m) => m.model_type === 'VC'),
  );

  constructor() {
    if (this.api.autorizados()) {
      this.api.cargarModelos();
    }
  }

  protected alternarModo(modo: Modo): void {
    this.modo.set(modo);
    this.transcripciones.set(null);
    this.glues.set(null);
  }

  protected onAudios(event: Event): void {
    const input = event.target as HTMLInputElement;
    const ficheros = [...(input.files ?? [])];
    if (!ficheros.length) return;
    const total = ficheros.reduce((acc, f) => acc + f.size, 0);
    this.audio.set({
      nombre:
        ficheros.length === 1
          ? ficheros[0].name
          : `${ficheros.length} archivos de audio`,
      archivos: ficheros.length,
      minutos: Math.max(1, Math.round(total / 40000)),
    });
  }

  protected onTranscripciones(event: Event): void {
    const input = event.target as HTMLInputElement;
    const ficheros = [...(input.files ?? [])];
    if (!ficheros.length) return;

    const texto = ficheros[0];
    const lector = new FileReader();
    lector.addEventListener('load', () => {
      const lineas = String(lector.result ?? '')
        .split(/\r?\n/)
        .filter((l) => l.trim()).length;
      this.transcripciones.set({
        nombre:
          ficheros.length === 1
            ? texto.name
            : `${ficheros.length} archivos de transcripción`,
        lineas,
      });
    });
    lector.readAsText(texto);
  }

  protected onGlues(event: Event): void {
    const input = event.target as HTMLInputElement;
    const ficheros = [...(input.files ?? [])];
    if (!ficheros.length) return;
    this.glues.set({
      nombre:
        ficheros.length === 1
          ? ficheros[0].name
          : `${ficheros.length} archivos de glottal sources`,
      archivos: ficheros.length,
    });
  }

  protected limpiarAudios(): void {
    this.audio.set(null);
  }

  protected limpiarTranscripciones(): void {
    this.transcripciones.set(null);
  }

  protected limpiarGlues(): void {
    this.glues.set(null);
  }

  protected toggleAjustes(): void {
    this.ajustesAbiertos.update((v) => !v);
  }

  protected cancelar(): void {
    this.router.navigate(['/modelos']);
  }

  protected iniciar(): void {
    // TODO: endpoint de entrenamiento pendiente en el backend
  }

  protected get necesitaTranscripciones(): boolean {
    return this.modo() === 'voz' || this.modo() === 'idioma';
  }

  protected get formularioValido(): boolean {
    if (this.nombre().trim().length === 0 || !this.audio()) {
      return false;
    }
    if (this.necesitaTranscripciones && !this.transcripciones()) {
      return false;
    }
    switch (this.modo()) {
      case 'voz':
        return !!this.modeloBase();
      case 'idioma':
        return this.idioma().trim().length > 0;
      case 'vc':
        return true;
    }
  }
}
