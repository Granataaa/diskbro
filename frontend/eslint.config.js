import compat from "eslint-plugin-compat";
import reactHooks from "eslint-plugin-react-hooks";
import simpleImportSort from "eslint-plugin-simple-import-sort";
import { defineConfig, globalIgnores } from "eslint/config";
import tseslint from "typescript-eslint";

export default defineConfig([
  globalIgnores(["dist", "coverage"]),
  // Comments that switch off or change a rule have no effect and are reported as warnings.
  { linterOptions: { noInlineConfig: true } },
  {
    files: ["**/*.{ts,tsx,mts,cts}"],
    extends: [tseslint.configs.recommendedTypeChecked, reactHooks.configs.flat.recommended],
    plugins: { "simple-import-sort": simpleImportSort },
    languageOptions: { parserOptions: { projectService: true } },
    rules: {
      "simple-import-sort/imports": "error",
      "@typescript-eslint/ban-ts-comment": ["error", { "ts-expect-error": true }],
      "no-warning-comments": ["error", { terms: ["prettier-ignore"], location: "start" }],
    },
  },
  {
    // Browser code must only use Web APIs that every browser in `browserslist` (package.json) has.
    files: ["src/**/*.{ts,tsx}"],
    ignores: ["src/**/*.test.{ts,tsx}"],
    extends: [compat.configs["flat/recommended"]],
    rules: {
      // eslint-plugin-compat cannot see static methods: ban those the browsers above lack.
      "no-restricted-properties": [
        "error",
        { object: "URL", property: "parse", message: "Use new URL() in try/catch." },
        { object: "URL", property: "canParse", message: "Use new URL() in try/catch." },
      ],
    },
  },
]);
