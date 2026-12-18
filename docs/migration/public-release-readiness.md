# Public release readiness

Reviewed local checkpoint `13d8da29`. No push, deployment, rights determination, or new scan verification was performed.

| Material | What is in the archive | Default until cleared |
| --- | --- | --- |
| Book text | 1,617 articles fully scan-verified; 285 exceptions (168 with an open finding, 117 earlier-batch exceptions). | Keep offline. Scan accuracy does not establish sharing permission. Do not publish the legacy HTML or search data as a substitute for the verified preview. |
| Scans and illustrations | 14 original PDFs, extracted illustrations and restored crops. Review evidence also includes images taken from the scans. | Do not include in a public release without separate permission or another documented basis. |
| Project software and notes | Build tools, reader code, dependency notices, documentation and review records. | Identify what the project owner wrote and what came from upstream. Verify permission for reused code and assets. Keep evidence, review notes and source data out of any initial landing page. |

No project-level license or explicit redistribution grant was found in the checked-in top-level files or README. That is not a determination that permissions do or do not exist. The upstream demo link is not a grant. For any proposed book material, record the edition, the material covered (transcripts, scans, or illustrations), and the source and scope of the permission before including it. Until then the 1,617-article preview remains a local file.

## Recommended first public step, if the owner wants one

1. Create a **separate, new repository** for a project landing page. Publish only original project prose, aggregate verification statistics, and any separately cleared content. Do not copy the archive's history or push its branch. The checked-in root links to the legacy reader and exports. This repository also retains older commits with generated exports that were later removed from the tree.
2. Inventory the exact public files before upload. For a landing page, an explicit allowlist such as `index.html` and a self-authored stylesheet is sufficient. Ensure no scans, book text, evidence, legacy search data, exports, or links into a private archive are included.
3. Only after explicit approval, configure [GitHub Pages publishing](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site) for that clean repository and verify the live file set matches the reviewed one. Treat Pages on personal GitHub as public, not as a private preview.
