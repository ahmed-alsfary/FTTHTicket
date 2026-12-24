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