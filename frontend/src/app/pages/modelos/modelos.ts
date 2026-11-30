import {
  Component,
  computed,
  inject,
  signal,
  TemplateRef,
  viewChild,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { ApiService, type Modelo } from '../../core/api.service';
import { Columna, TablaComponent } from '../../shared/tabla/tabla';

@Component({
  imports: [FormsModule, TablaComponent],
  selector: 'app-modelos',
  templateUrl: './modelos.html',
  styleUrl: './modelos.css',
})
export class Modelos {
  private readonly api = inject(ApiService);
  private readonly router = inject(Router);

  protected readonly busqueda = signal('');
  protected readonly tipo = signal('');
  protected readonly pagina = signal(1);
  protected readonly limite = 12;
  protected readonly items = signal<Modelo[]>([]);
  protected readonly total = signal(0);
  protected readonly paginas = signal(1);

  protected readonly tplNombre = viewChild<TemplateRef<{ $implicit: Modelo }>>('tplNombre');
  protected readonly tplTipo = viewChild<TemplateRef<{ $implicit: Modelo }>>('tplTipo');
  protected readonly tplIdioma = viewChild<TemplateRef<{ $implicit: Modelo }>>('tplIdioma');
  protected readonly tplVisibilidad = viewChild<TemplateRef<{ $implicit: Modelo }>>('tplVisibilidad');
  protected readonly tplEstado = viewChild<TemplateRef<{ $implicit: Modelo }>>('tplEstado');

  protected readonly columnas = computed<Columna<Modelo>[]>(() => [
    {
      clave: 'nombre',
      etiqueta: 'Modelo',
      clase: 'audio',
      celda: this.tplNombre()!,
    },
    { clave: 'tipo', etiqueta: 'Tipo', clase: 'tiny', celda: this.tplTipo()! },
    { clave: 'idioma', etiqueta: 'Idioma', clase: 'tiny', celda: this.tplIdioma()! },
    {
      clave: 'visibilidad',
      etiqueta: 'Visibilidad',
      clase: 'tiny',
      celda: this.tplVisibilidad()!,
    },
    {
      clave: 'estado',
      etiqueta: 'Estado',
      clase: 'tiny',
      celda: this.tplEstado()!,
    },
  ]);

  constructor() {
    this.cargar();
  }

  protected readonly trackPorId = (m: Modelo): string => m.models_id;

  protected cargar(): void {
    this.api
      .listarModelos({
        pagina: this.pagina(),
        limite: this.limite,
        tipo: this.tipo() || null,
        estado: 'completed',
      })
      .subscribe({
        next: (res) => {
          const b = this.busqueda().trim().toLowerCase();
          const filtrado = b
            ? res.items.filter((m) =>
                m.name.toLowerCase().includes(b),
              )
            : res.items;
          this.items.set(filtrado);
          this.total.set(res.total);
          this.paginas.set(res.pages);
        },
        error: () => this.items.set([]),
      });
  }

  protected cambiarPagina(direccion: -1 | 1): void {
    const destino = this.pagina() + direccion;
    if (destino < 1 || destino > this.paginas()) return;
    this.pagina.set(destino);
    this.cargar();
  }

  protected usar(m: Modelo): void {
    this.api.usarModelo(m);
    this.router.navigate(['/crear']);
  }

  protected visibilidadTexto(m: Modelo): string {
    return m.is_public ? 'Público' : 'Privado';
  }

  protected idiomaTexto(codigo: string): string {
    const mapa: Record<string, string> = {
      a: 'Alemán',
      b: 'Catalán',
      c: 'Chino',
      e: 'Español',
      f: 'Francés',
      h: 'Hindi',
      i: 'Italiano',
      j: 'Japonés',
      k: 'Coreano',
      o: 'Polaco',
      p: 'Portugués',
      r: 'Ruso',
      t: 'Turco',
      z: 'Chino mandarín',
    };
    return mapa[codigo] ?? codigo;
  }

  protected estadoTexto(estado: string): string {
    const mapa: Record<string, string> = {
      completed: 'Listo',
      pending: 'Pendiente',
      processing: 'Procesando',
      error: 'Error',
    };
    return mapa[estado] ?? estado;
  }
}
