import { Component, DestroyRef, inject, signal } from '@angular/core';
import { Router, RouterOutlet, NavigationEnd } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Navbar } from './layout/navbar/navbar';
import { Footer } from './layout/footer/footer';

@Component({
  imports: [RouterOutlet, Navbar, Footer],
  selector: 'app-root',
  templateUrl: './app.html',
  styleUrl: './app.css',
})
export class App {
  private readonly router = inject(Router);
  protected readonly standalone = signal(false);

  constructor() {
    const esStandalone = (url: string) => url.startsWith('/docs');
    this.standalone.set(esStandalone(this.router.url));
    this.router.events
      .pipe(takeUntilDestroyed(inject(DestroyRef)))
      .subscribe((e) => {
        if (e instanceof NavigationEnd) {
          this.standalone.set(esStandalone(e.urlAfterRedirects));
        }
      });
  }
}
