import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { HttpErrorResponse } from '@angular/common/http';
import { RouterLink } from '@angular/router';
import { ApiService } from '../../core/api.service';

@Component({
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [FormsModule, RouterLink],
  selector: 'app-solicitar',
  templateUrl: './solicitar.html',
  styleUrl: './solicitar.css',
})
export class Solicitar {
  private readonly api = inject(ApiService);

  protected readonly email = signal('');
  protected readonly name = signal('');
  protected readonly message = signal('');
  protected readonly error = signal<string | null>(null);
  protected readonly enviado = signal(false);
  protected readonly enviando = signal(false);

  protected get listo(): boolean {
    return (
      this.email().trim().length > 3 &&
      /\w+@\w+\.\w+/.test(this.email().trim()) &&
      this.name().trim().length > 0
    );
  }

  protected enviar(): void {
    if (!this.listo || this.enviando()) return;
    this.enviando.set(true);
    this.error.set(null);
    this.api.solicitarCuenta(this.email().trim(), this.name().trim(), this.message().trim()).subscribe({
      next: () => {
        this.enviado.set(true);
        this.enviando.set(false);
      },
      error: (err: HttpErrorResponse) => {
        this.error.set(err.error?.detail ?? 'No se pudo enviar la solicitud.');
        this.enviando.set(false);
      },
    });
  }
}
