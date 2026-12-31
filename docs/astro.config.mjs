import { defineConfig } from "astro/config";
import starlight from "@astrojs/starlight";
import starlightLlmsTxt from "starlight-llms-txt";

export default defineConfig({
  site: "https://cmendezs.github.io",
  base: "/mcp-eracun-hr/",
  integrations: [
    starlight({
      title: "mcp-eracun-hr",
      description: "Croatian eRacun (CIUS-HR): build, validate and read UBL invoices",
      customCss: ["./src/styles/docs-theme.css"],
      social: [
        { icon: "github", label: "GitHub", href: "https://github.com/cmendezs/mcp-eracun-hr" },
      ],
      sidebar: [
        { label: "Overview", link: "/" },
        { label: "Tools", link: "/tools/" },
        { label: "Changelog", link: "/changelog/" },
        { label: "Contributing", link: "/contributing/" },
        { label: "Security", link: "/security/" },
        { label: "Code of Conduct", link: "/code-of-conduct/" },
      ],
      plugins: [
        starlightLlmsTxt({
          projectName: "mcp-eracun-hr",
          description: "Croatian eRacun (CIUS-HR): build, validate and read UBL invoices",
          customSets: [
            {
              label: "Key links",
              description: "PyPI and MCP registry entries",
              links: ["https://pypi.org/project/mcp-eracun-hr/", "https://registry.modelcontextprotocol.io/v0/servers?search=io.github.cmendezs/mcp-eracun-hr"],
            },
          ],
        }),
      ],
    }),
  ],
});
