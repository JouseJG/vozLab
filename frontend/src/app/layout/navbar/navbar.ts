import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  inject,
  signal,
} from '@angular/core';
import { DecimalPipe } from '@angular/common';
import { Router } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

type Vista = 'crear' | 'audios' | 'modelos';

@Component({
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [DecimalPipe],
  selector: 'app-navbar',
  templateUrl: './navbar.html',
  styleUrl: './navbar.css',
})
export class Navbar {
  protected readonly creditos = 7140;
  protected readonly vista = signal<Vista>('crear');

  private readonly router = inject(Router);

  constructor() {
    this.sincronizar(this.router.url);
    this.router.events
      .pipe(takeUntilDestroyed(inject(DestroyRef)))
      .subscribe(() => this.sincronizar(this.router.url));
  }

  protected cambiar(vista: Vista): void {
    this.vista.set(vista);
    this.router.navigate(['/', vista]);
  }

  private sincronizar(url: string): void {
    const coincidencia = (['crear', 'audios', 'modelos'] as const).find(
      (v) => url.startsWith(`/${v}`),
    );
    if (coincidencia) {
      this.vista.set(coincidencia);
    }
  }
}
