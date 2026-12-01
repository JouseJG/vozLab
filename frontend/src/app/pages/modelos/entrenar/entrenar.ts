import {
  Component,
  computed,
  effect,
  inject,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { ApiService } from '../../../core/api.service';

type Modo = 'vc';

interface ArchivoAudio {
  nombre: string;
  ficheros: File[];
  archivos: number;
  minutos: number;
}

@Component({
  imports: [FormsModule, RouterLink],
  selector: 'app-entrenar',
  templateUrl: './entrenar.html',
  styleUrl: './entrenar.css',
})
export class Entrenar {
  private readonly api = inject(ApiService);
  private readonly router = inject(Router);

  protected readonly modo = signal<Modo>('vc');
  protected readonly nombre = signal('');
  protected readonly audio = signal<ArchivoAudio | null>(null);
  protected readonly ajustando = signal(false);
  protected readonly epochs = signal(100);
  protected readonly batchSize = signal(4);
  protected readonly sampleRate = signal('40000');
  protected readonly enviando = signal(false);
  protected readonly errorLocal = signal<string | null>(null);

  protected readonly entreno = this.api.entreno;

  constructor() {
    effect(() => {
      const estado = this.entreno()?.status;
      if (estado === 'completed') {
        this.enviando.set(false);
        this.router.navigate(['/modelos']);
      }
      if (estado === 'error') {
        this.enviando.set(false);
        this.errorLocal.set('El entrenamiento ha fallado.');
      }
    });
  }

  protected alternarModo(_modo: Modo): void {}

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
      ficheros,
      archivos: ficheros.length,
      minutos: Math.max(1, Math.round(total / 64000)),
    });
  }

  protected limpiarAudios(): void {
    this.audio.set(null);
  }

  protected toggleAjustes(): void {
    this.ajustando.update((v) => !v);
  }

  protected cancelar(): void {
    this.router.navigate(['/modelos']);
  }

  protected iniciar(): void {
    const origen = this.audio();
    if (!this.formularioValido || !origen || this.enviando()) return;
    this.enviando.set(true);
    this.errorLocal.set(null);

    this.api.entrenarVC({
      nombre: this.nombre().trim(),
      ficheros: origen.ficheros,
      epochs: this.epochs(),
      batchSize: this.batchSize(),
      sampleRate: this.sampleRate(),
    });
  }

  protected estadoTexto(estado: string): string {
    const mapa: Record<string, string> = {
      pending: 'en cola',
      processing: 'entrenando',
      completed: 'completado',
      error: 'error',
    };
    return mapa[estado] ?? estado;
  }

  protected get formularioValido(): boolean {
    if (this.nombre().trim().length === 0 || !this.audio()) {
      return false;
    }
    if (this.audio()!.archivos < 3) {
      return false;
    }
    return true;
  }
}
