// Q8 differential test: GL quotes computed by unfoldingWord's tsv-quote-converters from the SAME pinned
// sources utnbuild uses (no downloads: USFM is passed in).
// usage: node run.mjs BOOK tn.tsv ult.usfm orig.usfm out.tsv
import { readFileSync, writeFileSync } from 'node:fs';
import { addGLQuoteCols } from 'tsv-quote-converters';

const [book, tsvPath, ultPath, origPath, outPath] = process.argv.slice(2);
const link = 'unfoldingWord/en_ult/v92';
const result = await addGLQuoteCols({
  bibleLinks: [link],
  bookCode: book.toLowerCase(),
  tsvContent: readFileSync(tsvPath, 'utf8'),
  trySeparatorsAndOccurrences: false,   // exact Quote/Occurrence, like utnbuild
  quiet: true,
  usePreviousGLQuotes: false,
  bibleContents: { [link]: readFileSync(ultPath, 'utf8') },
  olBibleContent: readFileSync(origPath, 'utf8'),
});
writeFileSync(outPath, result.output, 'utf8');
console.log(`${book}: ${result.errors.length} errors reported by tsv-quote-converters`);
for (const e of result.errors.slice(0, 5)) console.log('  ', String(e).slice(0, 200));
