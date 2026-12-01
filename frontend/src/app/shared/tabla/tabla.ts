import { Component, input, output, signal, TemplateRef } from '@angular/core';
import { NgTemplateOutlet } from '@angular/common';

export interface Columna<T> {
  clave: string;
  etiqueta: string;
  clase?: string;
  reproducir?: boolean;
  usar?: boolean;
  celda: TemplateRef<{ $implicit: T }>;
}

@Component({
  selector: 'app-tabla',
  imports: [NgTemplateOutlet],
  template: `
    <div class="tabla" role="table">
      <div class="cabecera" role="row">
        @for (col of columnas(); track col.clave) {
          <div class="celda" [class]="col.clase" role="columnheader">
            {{ col.etiqueta }}
          </div>
        }
        <div class="celda acciones-cab" role="columnheader"></div>
      </div>

      <div class="cuerpo" role="rowgroup">
        @for (fila of filas(); track idDe(fila)) {
          <div
            class="fila"
            role="row"
            [class.seleccionada]="seleccionada() === idDe(fila)"
            (click)="alSeleccionar(idDe(fila))"
          >
            @for (col of columnas(); track col.clave) {
              <div class="celda" [class]="col.clase">
                @if (col.reproducir) {
                  <button
                    type="button"
                    class="play"
                    [class.sonando]="reproduciendo()(fila)"
                    (click)="reproducir.emit(fila); $event.stopPropagation()"
                  >
                    <i
                      class="ph"
                      [class.ph-play]="!reproduciendo()(fila)"
                      [class.ph-pause]="reproduciendo()(fila)"
                      aria-hidden="true"
                    ></i>
                  </button>
                }
                <ng-container
                  [ngTemplateOutlet]="col.celda"
                  [ngTemplateOutletContext]="{ $implicit: fila }"
                ></ng-container>
              </div>
            }
            <div class="celda acciones">
              @if (usarTexto()) {
                <button
                  type="button"
                  class="accion usar"
                  (click)="usar.emit(fila); $event.stopPropagation()"
                >
                  {{ usarTexto() }}
                  <i class="ph ph-arrow-right" aria-hidden="true"></i>
                </button>
              }
              @if (mostrarDescarga()) {
                <button
                  type="button"
                  class="accion"
                  title="Descargar"
                  (click)="descargar.emit(fila); $event.stopPropagation()"
                >
                  <i class="ph ph-download-simple" aria-hidden="true"></i>
                </button>
              }
            </div>
          </div>
        } @empty {
          <div class="vacia">
            <p>{{ vacioMensaje() }}</p>
          </div>
        }
      </div>
    </div>

    @if (paginable()) {
      <div class="pie">
        <span class="total">{{ total() }} {{ textoTotal() }}</span>
        <div class="paginacion">
          <span class="pagina-info">
            Página {{ paginaActual() }} de {{ totalPaginas() || 1 }}
          </span>
          <div class="flechas">
            <button
              type="button"
              class="flecha"
              [disabled]="paginaActual() <= 1"
              (click)="paginaAnterior.emit()"
            >
              <i class="ph ph-caret-left" aria-hidden="true"></i>
            </button>
            <button
              type="button"
              class="flecha"
              [disabled]="paginaActual() >= totalPaginas()"
              (click)="paginaSiguiente.emit()"
            >
              <i class="ph ph-caret-right" aria-hidden="true"></i>
            </button>
          </div>
        </div>
      </div>
    }
  `,
  styleUrl: './tabla.css',
})
export class TablaComponent<T> {
  readonly columnas = input.required<readonly Columna<T>[]>();
  readonly filas = input.required<readonly T[]>();
  readonly usarTexto = input<string | null>(null);
  readonly mostrarDescarga = input(true);
  readonly trackID = input<(fila: T) => string>((fila: T) => JSON.stringify(fila));

  readonly paginaActual = input(1);
  readonly totalPaginas = input(1);
  readonly total = input(0);
  readonly textoTotal = input('elementos');
  readonly paginable = input(true);
  readonly vacioMensaje = input('Sin resultados');

  readonly paginaAnterior = output<void>();
  readonly paginaSiguiente = output<void>();
  readonly usar = output<T>();
  readonly reproducir = output<T>();
  readonly reproduciendo = input<(fila: T) => boolean>(() => false);
  readonly descargar = output<T>();
    readonly seleccionada = signal<string | null>(null);

  protected idDe(fila: T): string {
    const fn = this.trackID();
    return typeof fn === 'function' ? fn(fila) : String(fila);
  }

  protected alSeleccionar(id: string): void {
    this.seleccionada.update((actual) => (actual === id ? null : id));
  }
}
