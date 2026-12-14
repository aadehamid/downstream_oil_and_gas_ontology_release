# The offline viewers

An assembled bundle of the release has two pages that show the ontology in a browser: the ontology viewer in the viewer folder and the Horoi reference page in the horoi_viewer folder. Both work offline. Each page is built from the approved package selection and carries its own copy of the release data, so it shows the release as built. A later change to a package does not change the page. The [viewer build guide](batches/B69-offline-viewer/README.md) gives the commands.

## What each viewer shows

The ontology viewer is the file index.html in the viewer folder. Its navigation opens the module overview, all ontology terms, the value streams, the customer lifecycle and the customer conceptual model. A reader can list terms as search results or as a hierarchy, and can search labels, definitions or IRIs. For a selected term, the page shows its definition and scope, its relationships, and all its properties and evidence. The page also has a release details section.

The Horoi reference page is the file index.html in the horoi_viewer folder. It reads like a reference. Its overview opens with the process tree and the customer lifecycle, then the value streams and the list of modules. A later section names three reading groups: business concepts, vocabulary, and rules and evidence. The page's guide offers three guided paths: the process tree, the customer lifecycle and the value streams. Its Measures and KPIs page lists the measures by recorded role. The page also shows how the modules connect, a term search, and a page on release and coverage. It uses the page styles of Horoi 0.3.2.

On both pages a reader can search by label or IRI, open a term directly, and follow a term's stated relationships into another module.

## Open a viewer

1. Unpack the bundle.
2. Open index.html in the viewer folder or in the horoi_viewer folder in a browser. The page needs no server and no network.
3. Check the source commit and the package versions that the page shows. They name the release data the page carries.

## What release data a viewer carries

Each page embeds the verified Turtle of the selected packages, including the package shapes, the catalogs and the other Turtle files that each manifest lists. The build uses the combined catalog when the package index records its hash. Each page shows the assembly commit and the inputs it used. Relative Turtle IRIs use the package path under the ontology namespace, so a page shows no local path.

The Horoi build also writes three files beside its page:

- build.json, which records the SHA-256 of the package index in `index_sha256` and the SHA-256 of the page in `page_sha256`, with the module versions and, for a build from a source commit, that commit.
- LICENSE.txt and NOTICE.txt: the Apache License 2.0 and the notice for Horoi's page styles.

Keep the licence and notice beside the Horoi page. The file migration audit checks them with the page.

## Rebuild a viewer

Maintainers build both viewers from the same package index. The [viewer build guide](batches/B69-offline-viewer/README.md) gives the commands. In outline:

1. Use an unmarked package index that lists the complete release candidate. For a preview, use a marked preview index and add the preview option to both builds and to the browser check.
2. Build each page outside the selected package directories. [build_candidate.py](batches/B69-offline-viewer/build_candidate.py) writes the ontology viewer. [build_reference.py](batches/B69-offline-viewer/build_reference.py) writes the Horoi page and its build record and notices.
3. Run both builds again with the check option. The check compares the pages, the build record and the notices with a fresh build and writes nothing.
4. Run [test_candidate_browser.mjs](batches/B69-offline-viewer/test_candidate_browser.mjs) with local Chrome. With network access blocked, it checks search, direct links, keyboard navigation and links between modules.

The [published-figures test](batches/B69-offline-viewer/test_viewer_published_figures.py) checks the figures on both pages against the selected RDF: the module versions, the distinct triple total, the concept counts, the broader links and the definitions.
