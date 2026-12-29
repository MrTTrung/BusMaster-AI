import tseslint from 'typescript-eslint';
import reactHooks from 'eslint-plugin-react-hooks';
import jsxA11y from 'eslint-plugin-jsx-a11y';

/*
 * `npm run lint`: TypeScript, React Hooks and accessibility rules, all as errors.
 *
 * Problems that existed when lint was added are recorded per file and rule in
 * eslint-suppressions.json; they are debt, not exceptions. Anything beyond the
 * recorded count fails. After fixing some of them, run `npm run lint:prune` so
 * they cannot come back. Do not add new ones with --suppress-*.
 */
export default tseslint.config(
  { ignores: ['dist', 'node_modules', 'coverage'] },
  {
    files: ['**/*.{ts,tsx}'],
    extends: [
      ...tseslint.configs.recommended,
      reactHooks.configs.flat.recommended,
      jsxA11y.flatConfigs.recommended,
    ],
    linterOptions: { reportUnusedDisableDirectives: 'error' },
    settings: {
      // Our own components that render these elements, so the rules see through them.
      'jsx-a11y': { components: { Button: 'button', Input: 'input', Textarea: 'textarea', Label: 'label' } },
    },
    rules: {
      'no-constant-binary-expression': 'error',
      'no-debugger': 'error',
      'no-self-assign': 'error',
      'no-unsafe-finally': 'error',
      'no-unused-expressions': 'off', // replaced by the TypeScript version of the same rule
      'react-hooks/exhaustive-deps': 'error',
      // Exact exceptions, not switched-off rules:
      // `role` on our own components is a prop (an account role), not an ARIA role.
      'jsx-a11y/aria-role': ['error', { ignoreNonDOM: true }],
      // A table shown as cards on phones (display: block) loses its table meaning unless the roles are written out.
      'jsx-a11y/no-redundant-roles': ['error', { nav: ['navigation'], thead: ['rowgroup'], tbody: ['rowgroup'] }],
      'jsx-a11y/no-interactive-element-to-noninteractive-role': ['error', { tr: ['none', 'presentation'], canvas: ['img'], td: ['cell'] }],
      // `_name` marks a value that is dropped on purpose, as tsc already accepts.
      '@typescript-eslint/no-unused-vars': ['error', { argsIgnorePattern: '^_', varsIgnorePattern: '^_', destructuredArrayIgnorePattern: '^_' }],
    },
  },
);
