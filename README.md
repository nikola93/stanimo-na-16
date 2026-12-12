# Stanimo na 16

Landing page for a public safety appeal: inspect schools, hospitals and other public buildings, so that the number of lives lost in the Novi Sad station canopy collapse (1 November 2024) never grows.

Built with Vue 3, TypeScript, Vite and Tailwind CSS.

## Development

```bash
npm install
npm run dev
```

`npm run build` type-checks the project and writes the production build to `dist/`.

## Changing the content

- All text is in `src/content/landing.ts`.
- Put images in `public/images/` and set the `src` of the matching image in `landing.ts`, e.g. `/images/stanica.jpg`. An empty `src` shows a placeholder.
- Colors and the font are in `src/style.css`.
