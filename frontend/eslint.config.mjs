import nextVitals from 'eslint-config-next/core-web-vitals';
import nextTs from 'eslint-config-next/typescript';

const config = [
  ...nextVitals,
  ...nextTs,
  {
    // Screens render JSON already validated by the FastAPI/Pydantic layer.
    // A generated OpenAPI client is on the roadmap; until then `any` is allowed at the view edge only.
    files: ['src/app/**/*.tsx', 'src/components/**/*.tsx', 'src/lib/**/*.ts*'],
    rules: { '@typescript-eslint/no-explicit-any': 'off' },
  },
  { ignores: ['.next/**', 'next-env.d.ts', 'playwright-report/**', 'test-results/**'] },
];

export default config;
