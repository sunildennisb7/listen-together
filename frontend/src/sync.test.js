import { describe, expect, it } from 'vitest';
import { bestOffset, clockSample, correction, expectedPosition } from './sync';

describe('clock sync', () => {
  it('works out the offset from one round trip', () => {
    // Sent at 100, server says 205.1, received at 100.2: server is ~105 seconds ahead.
    const s = clockSample(100, 205.1, 100.2);
    expect(s.roundTrip).toBeCloseTo(0.2);
    expect(s.offset).toBeCloseTo(105);
  });

  it('prefers the fastest sample', () => {
    expect(bestOffset([{ offset: 3, roundTrip: 0.5 }, { offset: 2, roundTrip: 0.05 }])).toBe(2);
    expect(bestOffset([])).toBe(0);
  });
});

describe('expectedPosition', () => {
  const state = { is_playing: true, position: 30, server_time: 1000 };

  it('moves forward with time while playing', () => {
    expect(expectedPosition(state, 1005, 0)).toBeCloseTo(35);
  });

  it('accounts for a clock that runs behind the server', () => {
    expect(expectedPosition(state, 995, 10)).toBeCloseTo(35);
  });

  it('stays put while paused', () => {
    expect(expectedPosition({ ...state, is_playing: false }, 2000, 0)).toBe(30);
  });
});

describe('correction', () => {
  it('leaves tiny drift alone', () => expect(correction(10.03, 10)).toEqual({ seekTo: null, rate: 1 }));
  it('slows down when slightly ahead', () => expect(correction(10.3, 10).rate).toBeLessThan(1));
  it('speeds up when slightly behind', () => expect(correction(9.7, 10).rate).toBeGreaterThan(1));
  it('jumps when far out', () => expect(correction(14, 10)).toEqual({ seekTo: 10, rate: 1 }));
});
