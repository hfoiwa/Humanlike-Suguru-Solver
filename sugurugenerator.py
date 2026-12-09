import sys
import random


#rows, columns, and total size
gridsize = [0, 0, 0]
cellgroups = []
groupcells = []
cellneighbors = []
groupmasks = []



minregionsize = 4
maxregionsize = 5
maxlayouts = 2000
maxremovals = 10


def printhelp():
    print("Usage: ", sys.argv[0], " [options]")
    print("Generates suguru boards with a unique solution")
    print("Each board is printed on its own line as space-separated numbers:")
    print("the row and column counts, then the starting digit of each cell")
    print("(0 for no digit), then the region number (1, 2, ...) of each cell")
    print("")
    print("-h --help             Print this message")
    print("--rows <n>            Number of rows in the board (default 8)")
    print("--cols <n>            Number of columns in the board (default 8)")
    print("--digs <n>            Minimum amount of starting digits)")
    print("--count <n>           Amount of boards to generate (default 1)")
    print("--solve               Output the solution after the board on the same line")

    return 0

def setregions(regions: list):
    global cellgroups
    global groupcells
    global cellneighbors
    global groupmasks

    cellgroups.clear()
    groupcells.clear()
    for i in range(len(regions)):
        cellgroups.append(regions[i])
        while len(groupcells) <= regions[i]:
            groupcells.append([])
        groupcells[regions[i]].append(i)

    groupmasks.clear()
    for group in groupcells:
        groupmasks.append(((1 << len(group)) - 1) << 1)

def setneighbors():
    global gridsize
    global cellneighbors

    cellneighbors.clear()
    for cell in range(gridsize[2]):
        cellneighbors.append(getcellneighbors(cell))

def getcellrow(cell: int):
    global gridsize

    return cell//(gridsize[1])

def getcellcol(cell: int):
    global gridsize

    return cell%(gridsize[1])

# Cells touching in any direction, including diagonals
def getcellneighbors(cell: int):
    global gridsize

    res = []
    cellrow = getcellrow(cell)
    cellcol = getcellcol(cell)

    for r in range(max(0, cellrow - 1), min(gridsize[0], cellrow + 2)):
        for c in range(max(0, cellcol - 1), min(gridsize[1], cellcol + 2)):
            neighbor = r * gridsize[1] + c
            if neighbor != cell:
                res.append(neighbor)

    return res

# Cells sharing an edge, used for keeping regions connected
def getcelladjacent(cell: int):
    global gridsize

    res = []
    cellrow = getcellrow(cell)
    cellcol = getcellcol(cell)

    if cellrow > 0:
        res.append(cell - gridsize[1])
    if cellrow < gridsize[0] - 1:
        res.append(cell + gridsize[1])
    if cellcol > 0:
        res.append(cell - 1)
    if cellcol < gridsize[1] - 1:
        res.append(cell + 1)

    return res

# Splits the board into connected regions of size 1 to maxregionsize
# Most regions end up between minregionsize and maxregionsize
# Returns the region of each cell, numbered from 0
def generateregions():
    global gridsize

    size = gridsize[2]
    regions = [-1] * size
    regionsizes = []

    order = list(range(size))
    random.shuffle(order)

    for start in order:
        if regions[start] != -1:
            continue

        index = len(regionsizes)
        target = random.randint(minregionsize, maxregionsize)
        regions[start] = index
        regioncells = [start]

        while len(regioncells) < target:
            frontier = []
            for cell in regioncells:
                for adj in getcelladjacent(cell):
                    if regions[adj] == -1 and adj not in frontier:
                        frontier.append(adj)

            if not frontier:
                break

            chosen = random.choice(frontier)
            regions[chosen] = index
            regioncells.append(chosen)

        regionsizes.append(len(regioncells))

    # Merge small regions into a neighboring region where there is room
    merged = True
    while merged:
        merged = False

        for index in sorted(range(len(regionsizes)), key=lambda k: regionsizes[k]):
            if regionsizes[index] == 0 or regionsizes[index] >= minregionsize:
                continue

            cells = [cell for cell in range(size) if regions[cell] == index]
            options = []
            for cell in cells:
                for adj in getcelladjacent(cell):
                    other = regions[adj]
                    if other != index and regionsizes[other] + regionsizes[index] <= maxregionsize:
                        options.append(other)

            if options:
                target = random.choice(options)
                for cell in cells:
                    regions[cell] = target
                regionsizes[target] += regionsizes[index]
                regionsizes[index] = 0
                merged = True
                break

    # Renumber the regions in reading order
    renumber = {}
    for cell in range(size):
        if regions[cell] not in renumber:
            renumber[regions[cell]] = len(renumber)
        regions[cell] = renumber[regions[cell]]

    return regions

# Backtracking search over a board where 0 is an empty cell
# Stops after finding limit solutions, or after maxnodes steps if nonzero
# Returns (amount of solutions found, first solution found or None, whether it gave up)
def searchgrid(startgrid: list, limit: int, randomize: bool = False, maxnodes: int = 0):
    global gridsize
    global cellgroups
    global cellneighbors
    global groupmasks
    global groupcells

    vals = startgrid.copy()
    size = gridsize[2]
    regused = [0] * len(groupcells)
    for i in range(size):
        if vals[i] != 0:
            regused[cellgroups[i]] |= 1 << vals[i]

    order = list(range(size))
    if randomize:
        random.shuffle(order)

    state = {"count": 0, "solution": None, "nodes": 0, "aborted": False}

    def candidates(cell):
        group = cellgroups[cell]
        mask = groupmasks[group] & ~regused[group]
        for neighbor in cellneighbors[cell]:
            if vals[neighbor] != 0:
                mask &= ~(1 << vals[neighbor])
        return mask

    def search():
        state["nodes"] += 1
        if maxnodes and state["nodes"] > maxnodes:
            state["aborted"] = True
            return

        # Pick the empty cell with the fewest possible digits
        best = -1
        bestmask = 0
        bestcount = 10
        for cell in order:
            if vals[cell] != 0:
                continue

            mask = candidates(cell)
            count = bin(mask).count("1")
            if count == 0:
                return
            if count < bestcount:
                best = cell
                bestmask = mask
                bestcount = count
                if count == 1:
                    break

        if best == -1:
            state["count"] += 1
            if state["solution"] is None:
                state["solution"] = vals.copy()
            return

        digs = [d for d in range(1, 10) if (bestmask >> d) & 1]
        if randomize:
            random.shuffle(digs)

        group = cellgroups[best]
        for dig in digs:
            vals[best] = dig
            regused[group] |= 1 << dig

            search()

            vals[best] = 0
            regused[group] &= ~(1 << dig)

            if state["count"] >= limit or state["aborted"]:
                return

    search()

    return (state["count"], state["solution"], state["aborted"])

# Finds a random complete valid digit assignment for the current regions
def generatesolution():
    global gridsize

    (count, solution, aborted) = searchgrid([0] * gridsize[2], 1, True, 50 * gridsize[2] + 1000)

    return solution

# Removes digits in random order, keeping only removals that leave exactly one solution
# Stops once only target digits remain, or when nothing else can be removed
def removedigits(solution: list, target: int):
    global gridsize

    start = solution.copy()
    remaining = gridsize[2]

    order = list(range(gridsize[2]))
    random.shuffle(order)

    for cell in order:
        if remaining <= target:
            break

        saved = start[cell]
        start[cell] = 0

        (count, _, _) = searchgrid(start, 2)
        if count == 1:
            remaining -= 1
        else:
            start[cell] = saved

    return start

def countdigits(board: list):
    return sum(1 for dig in board if dig != 0)

# Returns (starting board, solution, regions), or None if no board could be made
def generateboard(digs: int):
    best = None
    removals = 0

    for attempt in range(maxlayouts):
        regions = generateregions()
        setregions(regions)

        solution = generatesolution()
        if solution is None:
            continue

        start = removedigits(solution, digs)
        removals += 1

        if best is None or countdigits(start) < countdigits(best[0]):
            best = (start, solution, regions)

        if countdigits(best[0]) <= digs or removals >= maxremovals:
            break

    return best

def getboardstr(start: list, regions: list):
    global gridsize

    s = f"{gridsize[0]} {gridsize[1]}"
    for dig in start:
        s = s + " " + str(dig)
    for region in regions:
        s = s + " " + str(region + 1)

    return s

if __name__ == "__main__":
    def main():
        global gridsize

        args = sys.argv[1:]

        rows = 8
        cols = 8
        digs = -1
        count = 1
        outputsolution = False

        skipnext = False

        for i in range(0, len(args)):
            if skipnext:
                skipnext = False
                continue
            arg = args[i]

            if arg == "-h" or arg == "--help":
                printhelp()
                return 0
            elif arg == "--solve":
                outputsolution = True
            elif arg in ("--rows", "--cols", "--digs", "--count"):
                if i + 1 >= len(args) or not args[i + 1].isdigit():
                    print("Invalid syntax:", arg, "requires a non-negative number")
                    return 1

                value = int(args[i + 1])
                if arg == "--rows":
                    rows = value
                elif arg == "--cols":
                    cols = value
                elif arg == "--digs":
                    digs = value
                else:
                    count = value
                skipnext = True
            else:
                print("Invalid syntax: unknown argument", arg)
                return 1

        if rows <= 0 or cols <= 0:
            print("Invalid syntax: --rows and --cols must be positive")
            return 1

        gridsize[0] = rows
        gridsize[1] = cols
        gridsize[2] = rows * cols
        setneighbors()

        if digs == -1:
            digs = max(1, round(gridsize[2] * 0.35))
        elif digs > gridsize[2]:
            print("Invalid syntax: --digs can't be more than the amount of cells")
            return 1

        sys.setrecursionlimit(max(1000, gridsize[2] * 2 + 100))

        for i in range(count):
            board = generateboard(digs)

            if board is None:
                print("Failed to generate a board", file=sys.stderr)
                return 1

            (start, solution, regions) = board

            line = getboardstr(start, regions)
            if outputsolution:
                line = line + " " + " ".join(str(dig) for dig in solution)

            print(line)

        return 0


if __name__ == "__main__":
    sys.exit(main())
