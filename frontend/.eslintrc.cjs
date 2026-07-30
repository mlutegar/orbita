module.exports = {
  root: true,
  env: { browser: true, es2021: true },
  extends: ['eslint:recommended', 'plugin:react/recommended'],
  parserOptions: { ecmaVersion: 2021, sourceType: 'module', ecmaFeatures: { jsx: true } },
  plugins: ['react-hooks', 'react'],
  settings: { react: { version: 'detect' } },
  rules: {
    // Pega exatamente a classe de bug que já quebrou a tela duas vezes:
    // variável usada antes de ser declarada com const/let (TDZ em runtime,
    // só estoura no bundle minificado de produção, não em dev).
    'no-use-before-define': ['error', { functions: false, classes: false, variables: true }],
    'react-hooks/rules-of-hooks': 'error',
    'no-undef': 'off', // JSX/globals do browser cobertos, evita falso-positivo sem parser TS/React completo
    'no-unused-vars': ['error', { varsIgnorePattern: '^React$', args: 'none' }],
    'no-empty': 'off', // catch {} vazio é padrão intencional neste projeto
    'no-control-regex': 'off', // parsing de ANSI usa \x1b de propósito
    'react/prop-types': 'off',
    'react/react-in-jsx-scope': 'off', // JSX runtime automático do Vite
  },
  ignorePatterns: ['dist', 'node_modules'],
}
