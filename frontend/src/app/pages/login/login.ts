import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { HttpErrorResponse } from '@angular/common/http';
import { Router, RouterLink } from '@angular/router';
import { AuthService } from '../../core/auth.service';

@Component({
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [FormsModule, RouterLink],
  selector: 'app-login',
  templateUrl: './login.html',
  styleUrl: './login.css',
})
export class Login {
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);

  protected readonly email = signal('');
  protected readonly password = signal('');
  protected readonly error = signal<string | null>(null);
  protected readonly enviando = signal(false);

  constructor() {
    if (this.auth.autenticado()) {
      this.router.navigate(['/crear']);
    }
  }

  protected get listo(): boolean {
    return this.email().trim().length > 0 && this.password().length > 0;
  }

  protected async enviar(): Promise<void> {
    if (!this.listo || this.enviando()) return;
    this.enviando.set(true);
    this.error.set(null);
    try {
      await this.auth.login(this.email().trim(), this.password());
      await this.router.navigate(['/crear']);
    } catch (err) {
      this.error.set(this.mensaje(err));
    } finally {
      this.enviando.set(false);
    }
  }

  private mensaje(err: unknown): string {
    if (err instanceof HttpErrorResponse) {
      return err.error?.detail ?? 'No se pudo iniciar sesión.';
    }
    return 'No se pudo conectar con la API.';
  }
}
