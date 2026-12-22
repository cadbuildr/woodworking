# Cut lists

`cut_list(assembly)` walks an assembly, including nested groups, and groups
every `Beam`, `Board`, `Lumber` and `Panel` into rows: section, length and
material. Panels also report their edge banding.

```python
from cadbuildr.woodworking import TableFrame, cut_list, format_cut_list

table = TableFrame(length=1200, width=700, height=740)
print(format_cut_list(cut_list(table)))   # #, Qty, Stock, Material, T, W, L, Banding
```

## Lengths and stock

`optimize_lengths(rows, stock_length=2400, kerf=3, section=(38, 89))` packs
the pieces onto stock boards. Lengths are rough stock, tenons included.
A piece longer than the stock raises `CutListError`: use a longer
`stock_length`, or split the member with a scarf joint.

## Sheet goods

`nest_sheets(rows, sheet=(2440, 1220), kerf=4)` guillotine-nests the panels
onto sheets and keeps the grain along the 2440 side for plywood.
`format_sheets(...)` prints the layouts. `edge_banding_bom(rows)` gives the
tape per material: thickness + 4 mm wide, plus 25 mm per edge.

## Hardware

`hardware_bom(assembly)` counts the hardware parts by class, for example
`{"CupHinge (full overlay)": 2, "ShelfPin": 4}`. A part placed for a vendor
SKU is counted under that SKU's part number.

```python
from cadbuildr.woodworking import cut_list, edge_banding_bom, hardware_bom, nest_sheets

rows = cut_list(cab)
print(len(nest_sheets(rows, sheet=(2440, 1220), kerf=4)), "sheets")
edge_banding_bom(rows)
hardware_bom(cab)
```
