# Changelog

All notable changes to this board are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versions follow [Semantic Versioning](https://semver.org/) (tag `X.Y.Z`, no `v` prefix).
Keep entries short: the `[Unreleased]` section is printed on the schematic Revision History page.

## [Unreleased]

### Added

-   AD7190 front-end, 2 load-cell inputs
-   +3.3V -> TPS61086 6 V -> LT3042 +5VA
-   Self-contained libs and 3D models (lib/)
-   JLCPCB 4-layer rules and stackup
-   LTspice simulations (Simulation/LTspice)
-   openEMS layout coupling (Simulation/openEMS)
-   ESD protection and input filters on J1, J2 and J4, ferrite on +3.3V
-   Boost snubber R19/C31 (4.7 ohm, 470 pF), fitted
-   Heat, EMC and cable checks (Simulation/Thermal, Simulation/EMC, simulation.json)
-   JLCPCB order files with LCSC part numbers (Manufacturing/JLCPCB)

### Changed

-   Renamed to OPEN_WEIGHT, KiCad 10
-   Schematic restyled like OPEN_PHASE: A3 sheets, note panels, logo in title block
-   Boost and LDO sheets merged into Power Supply - Analog Rails (page 5)
-   Bottom silkscreen: test point tags, J1 pinout, load-cell wiring panel
-   3D animation re-rendered with kicad-cli, OPEN_PHASE style
-   Solder mask red (JLCPCB), silkscreen white
-   Load-cell routing redrawn, SENSE+/- tracks 0.4 mm
-   GND vias at layer changes and under TPS61086
-   R3 100 -> 680 ohm, SCLK limited to 3 MHz
-   Board version V2.0 on the top silkscreen; V1.0 is the first board built
-   Top silkscreen redrawn: board name, LED panel, block names
-   AD7190 runs on its internal clock: Y2, C24, C25 left out of the JLCPCB files

### Fixed

-   Connectors not linked to ADC in schematic
-   AD7190 solder-mask bridges
-   Load-cell inputs swapped on the top silkscreen: J4 is CELL 1, J2 is CELL 2
-   Missing 3D models of D5 to D10 (SOD-882 body, same size)
-   L1 silkscreen dot moved to the SW side: it marks the start of the winding
