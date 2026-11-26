import { ChangeDetectionStrategy, Component } from '@angular/core';
import { RouterLink } from '@angular/router';

@Component({
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink],
  selector: 'app-modelos',
  templateUrl: './modelos.html',
  styleUrl: './modelos.css',
})
export class Modelos {
  protected readonly modelos: { id: number; nombre: string; idioma: string; estado: string }[] = [];
}
