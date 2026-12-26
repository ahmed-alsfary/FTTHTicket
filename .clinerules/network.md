# Network Rules — FTTHTicket

## Network Infrastructure

| Entity | Description |
|--------|-------------|
| OLT | Optical Line Terminal |
| Ring | Fiber ring cable (288 cores) |
| ODF | Optical Distribution Frame (144 cores) |
| FDT | Fiber Distribution Terminal (24 ports) |
| FAT | Fiber Access Terminal |

## Network Layout

### Ring Structure
- 3 Ring cables
- 288 cores per ring
- 12 fibers per tube
- 24 Feeder tubes

### ODF Structure
- 6 ODFs
- 144 cores per ODF

### FDT Structure
- 24 ports per FDT
- Main lane and backup lane

## Core Allocation

### Fiber Status
| Code | Meaning |
|------|---------|
| `LIVE` | Active |
| `DARK` | Backup |

### Cable Types
| Entity | Description |
|--------|-------------|
| Ring Cable | 288 cores, 12 fibers per tube |
| Feeder Tube | Groups fibers in ring |
| Fiber | Individual fiber connection |

## Management Conventions

### OLT
- Multiple boards
- Each board has multiple ports
- Boards and ports configured separately

### Rings
- Code, core count, tube count
- Ring cables connect OLTs

### ODF
- Code, core count
- 144 cores per ODF

### FDT/FAT
- FDT: Fiber distribution terminal
- FAT: Fiber access terminal
- FAT linked to FDT
- Ring feeder colors: ring 1 أصفر (FDT 1–15, 25–31, 43), ring 2 بنفسجي (16–24), ring 3 أحمر (32–42)
- Extra red cabinets 44–46 and 87–90 keep feeder أحمر without joining the layout ring fiber map
- Cabinet coverage can be shared: each agent owns a FAT range inside the same FDT
- `/coverage` groups cabinets by ring feeder color, extra red cabinets outside ring 3, and Bnook, then lists agents with their cabinets
- Bnook cabinets are a separate numbering set from Sha3b
- Coverage area comes from the Excel area column; feeder `bnook` is used only when area is empty
- An unnumbered `FDT FAT` block belongs to leftover cabinets in that row after numbered FDT blocks are assigned; if no leftover cabinet remains, the unnumbered block is skipped
- A spaced hyphen such as `9 -11` or `31 -33` is a FAT range when the numbers ascend by more than 1