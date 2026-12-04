import { defineConfig } from "astro/config";
import site from "./src/data/site.json" with { type: "json" };

// The editor (PageStack) loads only when asked for: `EDITOR=dev astro dev` (npm run dev:editor).
// Plain `astro dev` / `astro build` never import it, so the public site is fully static.
// Explicit values only: $EDITOR is also the shell's default text editor.
const editor = process.env.EDITOR === "dev" || process.env.EDITOR === "1";
const { default: pagestack } = editor ? await import("@pirateandfox/pagestack") : {};
// The deployed editor (EDITOR=1 astro build) runs as a Cloudflare Worker (wrangler.editor.jsonc).
const deployedEditor = process.env.EDITOR === "1";
const { default: cloudflare } = deployedEditor && process.argv.includes("build") ? await import("@astrojs/cloudflare") : {};

/**
 * /blocks: every block in the library, one after another, with a labelled bar above each and a
 * theme switcher. It exists while developing and in the editor, never in the public build.
 */
function allBlocksPage() {
  return {
    name: "starter:all-blocks",
    hooks: {
      "astro:config:setup": ({ command, injectRoute }) => {
        if (command === "dev" || editor) {
          injectRoute({ pattern: "/blocks", entrypoint: "./src/editor/AllBlocks.astro", prerender: false });
          // Forms post here instead of the live send function: printed, never sent.
          injectRoute({ pattern: "/api/form", entrypoint: "./src/editor/form-dev.ts", prerender: false });
        }
      },
    },
  };
}

export default defineConfig({
  site: "https://pep4u-org.pages.dev",
  output: "static",
  ...(cloudflare ? { adapter: cloudflare({ prerenderEnvironment: "node", imageService: "passthrough", configPath: "wrangler.editor.jsonc" }) } : {}),
  devToolbar: { enabled: false },
  trailingSlash: "ignore",
  integrations: [
    allBlocksPage(),
    ...(editor
      ? [
          pagestack({
            renderer: "./src/components/SectionPage.astro",
            sections: "./src/sections/index.ts",
            siteName: site.name,
            // Local dev (npm run dev:editor): no login, saves write to the working tree.
            // Deployed editor (EDITOR=1): passkey login; saves commit to develop (previewed at
            // develop.pep4u-org.pages.dev) and Publish puts them on main, the public site.
            auth: deployedEditor ? "passkey" : "none",
            storage: deployedEditor ? "github" : "local",
            clientIpHeader: "cf-connecting-ip",
            github: { repo: "pagestack-sites/pep4u.org", branch: "develop", live: "main", stagingUrl: "https://develop.pep4u-org.pages.dev/" },
            // Articles and events open on their real page in the editor.
            previews: { articles: "./src/editor/previews/Article.astro", events: "./src/editor/previews/Event.astro" },
            // List pages that show saved changes in a deployed editor without a redeploy.
            liveRoutes: ["/", "/journal", "/events"],
          }),
        ]
      : []),
  ],
});
