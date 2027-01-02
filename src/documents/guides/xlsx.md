# Excel guide

For figures that someone will sort, filter or calculate with.

## Content
- Build the answer around one or more tables. Each table is about one kind of thing, with one row per item.
- Put one fact in each cell. Split "0.1% on buy and sell" into a rate column and a "Charged on" column.
- Put the unit in the column name, and only the number in the cell: "Rate (%)" and "0.1", not "0.1%".
- Write numbers without currency signs, commas or words: "100000", not "₹1,00,000".
- Use the same wording for the same value in every row, so that filters work.
- Leave a cell empty if the sources don't give the value. Never write "N/A" or guess.
- Keep what a rate is charged on. "0.15% of the premium" needs a "Charged on" column with "Premium".
- Put conditions and explanations in short paragraphs, not in the cells.

## Design
- One sheet per table, named after its section. Numbers are stored as numbers.
- A bold, frozen header row, columns as wide as their content, and no merged cells, because they break sorting.
- Data sheets have no source column. A last "Sources" sheet lists each source once, with its title and address.
- A "Notes" sheet holds the text.
- No cell runs as a formula.
