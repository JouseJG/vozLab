import { ChangeDetectionStrategy, Component } from '@angular/core';
import { RouterLink } from '@angular/router';

@Component({
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink],
  selector: 'app-audios',
  templateUrl: './audios.html',
  styleUrl: './audios.css',
})
export class Audios {
  protected readonly audios: { id: number; titulo: string; voz: string; creado: string }[] = [];
}
