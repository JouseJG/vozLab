import { ComponentFixture, TestBed } from '@angular/core/testing';
import { Audios } from './audios';

describe('Audios', () => {
  let component: Audios;
  let fixture: ComponentFixture<Audios>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [Audios],
    }).compileComponents();

    fixture = TestBed.createComponent(Audios);
    component = fixture.componentInstance;
    await fixture.whenStable();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
