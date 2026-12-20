# Sources and credits

The library stores source references and page or section locations in each [finding](../data/findings) and [reader guide](../data/guides). The images illustrate the topics. The links beneath the findings identify the evidence.

## Illustrations and measurements

- Katsushika Hokusai, [Under the Wave off Kanagawa](https://www.metmuseum.org/art/collection/search/45434), The Metropolitan Museum of Art, JP1847. Public domain, Met Open Access.
- Rosendahl, [Green leaves macro](https://commons.wikimedia.org/wiki/File:Green_leaves_macro.jpg). Public domain.
- Matija Podhraški, [Rosetta Stone in the British Museum](https://commons.wikimedia.org/wiki/File:Rosetta_stone.jpg). Public domain.
- The interactive GW150914 chart uses the LIGO and Virgo collaborations’ [Figure 1 data, version 6](https://dcc.ligo.org/LIGO-G1600204-v6/public) from [the discovery paper](https://arxiv.org/abs/1602.03837). The [event page](https://gwosc.org/events/GW150914/) describes the filtering and alignment. The chart uses the published filtered observations, including the supplied shifted and inverted Hanford series. The [preparation script](../tools/signal.py) keeps one sample in four and rounds strain in units of 10⁻²¹ to five decimals. The site draws its own plot.

## Software and type

- [Geist](../site/assets/geist-LICENSE.txt) and [Source Serif 4](../site/assets/serif-LICENSE.txt) come with their respective SIL Open Font Licenses.
- The topic graph uses a [local build of D3](../site/vendor/d3-LICENSE.txt) for force layout, selection, zoom, contours and paths. Rebuild it only when updating dependencies. From `tools/graph` run `npm ci --ignore-scripts` followed by `npm run build`. The generated bundle and notices live in `site/vendor`.
- Pages loads all fonts, code, chart data and images from this repository. It connects to the GitHub API for public queue and activity updates.
