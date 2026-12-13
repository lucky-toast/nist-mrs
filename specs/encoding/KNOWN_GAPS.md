# Known gaps: Encoding Standard

Text, links, and anchors match the original exactly. Four canonical lines differ: on the
headings that define "UTF-8 decoder" and "shared UTF-16 decoder", Bikeshed gives the bare
`ref-for-…` id to the heading's self-link and a numbered one to the link in the note below
it, while `mrs postprocess` numbers heading self-links after every other reference. The
order comes from Bikeshed's dfn-panel and id de-duplication passes and has not been
reproduced yet.
