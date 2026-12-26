# Hardware systems

A carcass is bored for a **hardware system**, not a hard-coded hinge. The
system (`cadbuildr.woodworking.systems`) gives the numbers that decide the
machining:

- the cup bore and its drilling-distance range
- the overlay constant for each arm crank
- how many hinges a door of a given height needs
- the mounting-plate holes on the side panel
- the runner lengths for the inside depth, the drawer-box width and the
  runner fixing holes

Each placed part carries the BOM line of the vendor SKU it was drilled for.

```python
from cadbuildr.woodworking import Carcass
from cadbuildr.woodworking.systems import hinge_systems, runner_systems

print(sorted(hinge_systems()), sorted(runner_systems()))
cab = Carcass(width=600, height=720, depth=560, doors=2,
              hinge_system="generic", runner_system="generic-ball-bearing")
```

## Generic systems

The generic systems are built from the data in `cadbuildr/woodworking/standards.py`
and keep the library's historic behaviour:

- hinge: `generic`
- runners: `generic-undermount`, `generic-ball-bearing`

## Vendor systems

Vendor catalog packages register their own systems when they are imported,
built from the vendor's published SKU data. Blum's systems (for example
`blum-clip-top-blumotion-110` for hinges) come from `cadbuildr-vendor-blum`.
That package is not published yet, so until it ships, only the generic
systems are available.

To register a system from your own code, use `register_hinge_system` or
`register_runner_system` with a `HingeSystem` or `RunnerSystem`.

## Limits

The part geometry stays the 35 mm cup and 32 mm system parts. A hinge system
that is not a 35 mm cup on the 45 / 9.5 pattern is rejected, because it needs
its own part classes first. Unknown system ids raise `HardwareSystemError`.
