# CSV guide

For figures that go into another program or a calculation. Nobody reads the file first, so it holds data only.

## Content
- Build exactly one table unless the facts really are of different kinds, with one row per item.
- Put one fact in each cell. Split "0.1% on buy and sell" into a rate column and a "Charged on" column.
- Put the unit in the column name, and only the number in the cell: "Rate (%)" and "0.1", not "0.1%".
- Write numbers without currency signs, commas or words: "100000", not "₹1,00,000".
- Use the same wording for the same value in every row.
- Leave a cell empty if the sources don't give the value. Never write "N/A" or guess.
- Keep what a rate is charged on. "0.15% of the premium" needs a "Charged on" column with "Premium".
- Put a condition that changes a figure in its own column, because text outside the table is not exported.

## Design
- The first row holds the column names. No title, notes or notice in the file.
- No source addresses. Only when the request asks for sources, a last "Source" column names each address once, on
  the first row that uses it.
- A blank line separates tables when there is more than one.
- UTF-8 with a byte order mark, so that Excel shows the rupee sign.
- No cell runs as a formula.
- If the facts contain no table, one row per paragraph with its section and source.
