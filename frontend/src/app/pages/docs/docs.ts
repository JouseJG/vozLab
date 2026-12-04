import { ChangeDetectionStrategy, Component, ViewEncapsulation, inject } from '@angular/core';
import { DomSanitizer, SafeHtml } from '@angular/platform-browser';
import { RouterLink } from '@angular/router';
import { SECCIONES, type Seccion } from './docs.data';

@Component({
  changeDetection: ChangeDetectionStrategy.OnPush,
  // None: el contenido de cada seccion llega por [innerHTML] y no recibe el
  // _ngcontent del componente. Los estilos deben aplicarse sin atributo de
  // encapsulacion, y los prefijamos por '.docs-page' para no ensuciar el global.
  encapsulation: ViewEncapsulation.None,
  imports: [RouterLink],
  selector: 'app-docs',
  templateUrl: './docs.html',
  styleUrl: './docs.css',
})
export class Docs {
  private readonly sanitizer = inject(DomSanitizer);

  /** Secciones (tambien alimentan el indice automatico). */
  readonly secciones: readonly Seccion[] = SECCIONES;

  /** HTML ya controlado (lo escribe el equipo en docs.data.ts). */
  protected html(cuerpo: string): SafeHtml {
    return this.sanitizer.bypassSecurityTrustHtml(cuerpo);
  }
}
