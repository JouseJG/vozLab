import { ChangeDetectionStrategy, Component, signal } from '@angular/core';
import { DecimalPipe } from '@angular/common';
import { Router } from '@angular/router';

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

  constructor(private readonly router: Router) {}

  protected cambiar(vista: Vista): void {
    if (this.vista() !== vista) {
      this.vista.set(vista);
      this.router.navigate(['/', vista]);
    }
  }
}
