import { describe, expect, it } from 'vitest';
import { validateBranch } from './organization';

describe('validateBranch', () => {
  it('accepts a valid branch', () => {
    expect(validateBranch({ code: 'HN-01', name: 'Hà Nội', address: '', phone: '' })).toEqual({});
  });

  it('requires code and name, ignoring surrounding spaces', () => {
    const errors = validateBranch({ code: '   ', name: '  ' });
    expect(errors.code).toBeTruthy();
    expect(errors.name).toBeTruthy();
  });

  it('applies the backend code pattern and length limits', () => {
    expect(validateBranch({ code: 'bad code', name: 'N' }).code).toBeTruthy();
    expect(validateBranch({ code: '-HN', name: 'N' }).code).toBeTruthy();
    expect(validateBranch({ code: 'A'.repeat(51), name: 'N' }).code).toBeTruthy();
    expect(validateBranch({ code: 'A'.repeat(50), name: 'N' }).code).toBeUndefined();
    expect(validateBranch({ code: 'HN', name: 'N'.repeat(256) }).name).toBeTruthy();
    expect(validateBranch({ code: 'HN', name: 'N', address: 'x'.repeat(501) }).address).toBeTruthy();
    expect(validateBranch({ code: 'HN', name: 'N', phone: '1'.repeat(51) }).phone).toBeTruthy();
  });
});
