import sys
import os
from itertools import combinations


#rows, columns, and total size
gridsize = [0, 0, 0]
grid = []
validdigs = []
cellgroups = []
groupcells = []
remgroupdigs = []

allrules = "orbnps"

# Maximum amount of rules the s-rule may apply after its assumption
maxsearchdepth = 3


def printhelp():
    print("Usage: ", sys.argv[0], " <file|grid>")
    print("A grid is given by two numbers (board x and y dimensions), followed by")
    print("the board with the starting digits and the board storing the regions for each cell")
    print("Numbers are delimited by spaces")
    print("A file consists of lines of grids")
    print("")
    print("-h --help             Print this message")
    print("--output <file>       Outputs to file")
    print("--steps               Output steps along with solution")
    print("--start               Output starting grid along with solution")
    print("--format              Print suguru boards in a human-readable format")
    print("--allow <rulestr>     Only allow these rules to be used")
    print("--disallow <rulestr>  Don't allow these rules to be used")
    print("--rules               Print the rules used in --steps")
    print("--filter <filter>     Filter out certain sudokus")
    print("")
    print("A filter is a comma-separated list of expressions")
    print("For example 'steps<=50' filters out solutions which")
    print("take more than 50 steps")
    print("Filters support the following variables:")
    print("xsize                Board column count")
    print("ysize                Board row count")
    print("size                 Board size")
    print("startdigs            The amount of starting digits")
    print("steps                The total amount of steps")
    print("rules                The amount of unique rules used")
    print("numx                 The amount of times rule 'x' was used")

    return 0

def printrules():
    print("Rules are of form rule(args)")
    print("")
    print("o(x,y)       Only possible digit at x is y")
    print("r(x,y)       Only possible place for y in the region is x")
    print("b(d,x1,...,xn) These cells block digit d from shared neighbors")
    # For example cells [2, 3], [2, 3] means no other 2 or 3 in group,
    # This also extends to just where n cells have non-zero subset of the same n digits, 
    # for example [2, 3], [3, 4], [2, 4] means no other 2, 3, or 4 in group
    print("n(x1,...,xn) These cells all have only the same n possible digits")
    # For example cells [2, 3], [2, 3, 4] with no 2 or 3 elsewhere means 4 can be removed
    print("p(x1,...,xn) These cells must all have the same set of digits")

    # For example s(5,3,o,14,2,r,6,1) means 3 can't be in cell 5, because then
    # o(14,2) followed by r(6,1) leaves a contradiction
    print("s(x,y,r1,...,rn) Digit y can't be in cell x, because assuming it and then applying")
    print("                 the rules r1,...,rn creates a contradiction")

def setgrid(gridstr: str):
    global grid
    global gridsize
    global cellgroups
    global groupcells

    gridlist = gridstr.split()
    gridsize[0] = int(gridlist[0])
    gridsize[1] = int(gridlist[1])
    gridsize[2] = gridsize[0] * gridsize[1]

    grid.clear()
    for i in range(2, gridsize[2] + 2):
        grid.append(gridlist[i])

    cellgroups.clear()
    groupcells.clear()
    for i in range(gridsize[2] + 2, gridsize[2] * 2 + 2):
        cellgroups.append(int(gridlist[i]) - 1)
        while len(groupcells) < int(gridlist[i]):
            groupcells.append([])
        groupcells[int(gridlist[i]) - 1].append(i - gridsize[2] - 2)

def validategrid(printerr: bool = True):
    global grid
    global gridsize
    global cellgroups

    if len(gridsize) != 3 or gridsize[0] <= 0 or gridsize[1] <= 0:
        if printerr:
            print("Invalid grid: dimensions must be positive")
        return False

    if len(grid) != gridsize[2]:
        if printerr:
            print("Invalid grid: ", grid, "\nGrid is incorrect size")
        return False
    if len(cellgroups) != gridsize[2]:
        if printerr:
            print("Invalid grid: region data is incorrect size")
        return False

    for i in range(len(grid)):
        if not grid[i].isdigit():
            if printerr:
                print("Invalid grid: ", grid, "\nGrid must contain only digits")
            return False

    for region in range(len(groupcells)):
        size = len(groupcells[region])
        if size <= 0 or size > 9:
            if printerr:
                print("Invalid grid: region", region + 1, "has invalid size", size)
            return False

        seen = set()
        for cell in groupcells[region]:
            if grid[cell] == "0":
                continue
            dig = int(grid[cell])
            if dig < 1 or dig > size or dig in seen:
                if printerr:
                    print("Invalid grid: invalid or duplicate starting digit in region")
                return False
            seen.add(dig)

    for i in range(gridsize[2]):
        if grid[i] == "0":
            continue
        for neighbor in getcellneighbors(i):
            if grid[neighbor] == grid[i]:
                if printerr:
                    print("Invalid grid: duplicate adjacent starting digit")
                return False

    return True

def verifysolution(grid):
    global gridsize
    global groupcells

    for group in groupcells:
        seen = set()
        size = len(group)

        for cell in group:
            if grid[cell] == "0":
                return False

            dig = int(grid[cell])
            if dig < 1 or dig > size or dig in seen:
                return False
            seen.add(dig)

    for cell in range(gridsize[2]):
        c = grid[cell]
        for neighbor in getcellneighbors(cell):
            if grid[neighbor] == c:
                return False

    return True

def filtergrid(filter: str, steps: list, start: list, gridsize: list):
    translation = str.maketrans("", "", " \t\n\r")
    filter = filter.translate(translation)

    if filter == "":
        return True

    variables = {"xsize" : gridsize[1], "ysize" : gridsize[0], "size" : gridsize[2], "startdigs" : 0, "steps" : len(steps), "rules" : 0}
    for rule in allrules:
        variables["num" + rule] = 0
    
    for step in steps:
        key = "num" + step[0]
        variables[key] += 1
        if variables[key] == 1:
            variables["rules"] += 1

    for startdig in start:
        if startdig != "0":
            variables["startdigs"] += 1


    subfilters = filter.split(",")

    for subfilter in subfilters:
        leftside = ""
        comparator = ""
        rightside = ""
        phase = 0

        for i in range(len(subfilter)):
            c = subfilter[i]

            if c == ">" or c == "<" or c == "=":
                if phase == 2:
                    return True # If invalid filter, default to True
                phase = 1
                comparator = comparator + c
            elif phase == 0:
                leftside = leftside + c
            else:
                rightside = rightside + c
                phase = 2

        if leftside == "" or rightside == "":
            return True

        leftval = 0
        rightval = 0
        if variables.get(leftside, None) != None:
            leftval = variables.get(leftside)
        elif leftside.isdigit():
            leftval = int(leftside)
        else:
            return True
        if variables.get(rightside, None) != None:
            rightval = variables.get(rightside)
        elif rightside.isdigit():
            rightval = int(rightside)
        else:
            return True

        res = False
        if comparator == ">":
            res = leftval > rightval
        elif comparator == "<":
            res = leftval < rightval
        elif comparator == ">=":
            res = leftval >= rightval
        elif comparator == "<=":
            res = leftval <= rightval
        elif comparator == "==":
            res = leftval == rightval
        else:
            return True

        if res == True:
            continue
        else:
            return False


    return True

def getgridstr(grid, formatted = False, withsize = False, withregions = False):
    global gridsize

    s = ""
    if not formatted:
        if withsize:
            s = f"{gridsize[0]} {gridsize[1]} "
        for i in range(len(grid)):
            if i != 0:
                s = s + " "
            s = s + str(grid[i])
        if withregions:
            for i in range(len(grid)):
                s = s + " " + str(getcellgroup(i) + 1)
    
    else:
        if withsize:
            s = f"{gridsize[0]} {gridsize[1]}\n"
        
        for i in range(len(grid)):
            s = s + f" {grid[i]} "
            if i%(gridsize[1]) == (gridsize[1] - 1):
                s = s + "\n"

        if withregions:
            for i in range(len(grid)):
                s = s + f" {getcellgroup(i) + 1} "
                if i%(gridsize[1]) == (gridsize[1] - 1):
                    s = s + "\n"
    
    return s

def gridsolved():
    return not ("0" in grid)

def getcellrow(cell: int):
    global gridsize

    return cell//(gridsize[1])

def getcellcol(cell: int):
    global gridsize

    return cell%(gridsize[1])

def getcellgroup(cell: int):
    
    return cellgroups[cell]


def getgroupcells(group: int):
    global groupcells

    return groupcells[group]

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


def countcellspossibledigcounts(cells):
    global validdigs

    res = {"1" : 0, "2" : 0, "3" : 0, "4" : 0, "5" : 0,"6" : 0, "7" : 0,"8" : 0, "9" : 0}

    for i in cells:
        for c in validdigs[i]:
            res[c] += 1

    return res

def findpossibledigincells(cells, dig: str):
    global validdigs

    for i in cells:
        if dig in validdigs[i]:
            return i

    return -1

def gridcellisset(cell: int):
    return grid[cell] != "0"

# Generate all n-element subsets of 1-9 (ordered)
def generatesubsets(n: int):
    cur = [i for i in range(1, n + 1)]
    yield cur

    while True:

        incindex = n - 1
        while cur[incindex] == 9 + incindex - (n - 1):
            incindex -= 1
            if incindex == -1:
                return

        newdig = cur[incindex] + 1
        for ind in range(incindex, n):
            if newdig > 9:
                return

            cur[ind] = newdig
            newdig += 1

        yield cur

def generatestrsubsets(n: int):
    cur = ""
    for i in range(1, n + 1):
        cur = cur + str(i)
    yield cur

    while True:

        incindex = n - 1
        while int(cur[incindex]) == 9 + incindex - (n - 1):
            incindex -= 1
            if incindex == -1:
                return

        newdig = int(cur[incindex]) + 1
        for ind in range(incindex, n):
            if newdig > 9:
                return

            cur = cur[:ind] + str(newdig) + cur[ind+1:]
            newdig += 1

        yield cur

def isstrsubset(subsetstr: str, wholestr: str):
    subsetlen = len(subsetstr)
    if subsetlen == 0:
        return True
    subseti = 0

    for i in range(0, len(wholestr)):
        if wholestr[i] == subsetstr[subseti]:
            subseti += 1

            if subseti == subsetlen:
                return True

    return False

def strhaschars(checkstr: str, chars: str):
    res = ""
    charslen = len(chars)

    for i in range(charslen):
        if chars[i] in checkstr:
            res = res + chars[i]

    return (len(res) != 0, res)

def strlackschars(checkstr: str, chars: str):
    res = ""
    charslen = len(chars)

    for i in range(charslen):
        if chars[i] not in checkstr:
            res = res + chars[i]

    return (len(res) != 0, res)

# Resets validdigs and remgroupdigs
def resetgridparams():
    global grid
    global gridsize
    global validdigs
    global remgroupdigs

    validdigs.clear()
    for i in range(gridsize[2]):
        region_size = len(getgroupcells(getcellgroup(i)))
        validdigs.append("123456789"[:region_size])

    remgroupdigs.clear()
    for i in range(len(groupcells)):
        region_size = len(getgroupcells(i))
        remgroupdigs.append("123456789"[:region_size])

    for i in range(gridsize[2]):
        c = grid[i]
        if c != "0":
            updategridparams(i)


def updategridparams(i: int):
    global grid
    global gridsize
    global validdigs
    global remgroupdigs

    c = grid[i]
    if c != "0":
        validdigs[i] = c

        group = getcellgroup(i)
        remgroupdigs[group] = remgroupdigs[group].replace(c, "")

        for celli in getgroupcells(group):
            if i != celli:
                validdigs[celli] = validdigs[celli].replace(c, "")

        for celli in getcellneighbors(i):
            validdigs[celli] = validdigs[celli].replace(c, "")


# A contradiction is a cell with no valid digits,
# or a region digit with no cell left where it can go
def hascontradiction():
    global grid
    global validdigs
    global remgroupdigs

    for i in range(gridsize[2]):
        if grid[i] == "0" and validdigs[i] == "":
            return True

    for region_cells, remaining in zip(groupcells, remgroupdigs):
        for dig in remaining:
            if findpossibledigincells(region_cells, dig) == -1:
                return True

    return False

# Applies changes from a rule to a grid that may be contradictory
# Returns False if a change turns out to be impossible
def applysimchanges(changes):
    global grid
    global validdigs

    for (cell, candidates) in changes:
        if grid[cell] != "0":
            if len(candidates) == 1 and candidates != grid[cell]:
                return False
            continue

        remaining = "".join(dig for dig in validdigs[cell] if dig in candidates)
        if remaining == "":
            return False

        if len(remaining) == 1:
            grid[cell] = remaining
            updategridparams(cell)
        else:
            validdigs[cell] = remaining

    return True

# Assumes dig is in cell and applies up to maxsearchdepth rules
# Returns the list of rule strings leading to a contradiction, or None if there is none
# Modifies the grid, so the caller has to restore it
def findcontradiction(cell: int, dig: str, subrules: str):
    global grid

    grid[cell] = dig
    updategridparams(cell)

    steps = []
    if hascontradiction():
        return steps

    for _ in range(maxsearchdepth):
        (success, step, changes) = applyrules(subrules)
        if not success:
            return None

        steps.append(step)

        if not applysimchanges(changes) or hascontradiction():
            return steps

    return None

# Proof by contradiction: if assuming a cell has a digit leads to a cell with
# no valid digits using the other rules, the cell can't have that digit
# Cells with the fewest valid digits are tried first
def applysearch(rules: str):
    global grid
    global validdigs
    global remgroupdigs

    subrules = "orbnp" if rules == "*" else rules.replace("s", "")

    savedgrid = grid.copy()
    saveddigs = validdigs.copy()
    savedrem = remgroupdigs.copy()

    cells = [i for i in range(gridsize[2]) if grid[i] == "0" and len(validdigs[i]) >= 2]
    cells.sort(key=lambda i: len(saveddigs[i]))

    for cell in cells:
        for dig in saveddigs[cell]:
            steps = findcontradiction(cell, dig, subrules)

            grid[:] = savedgrid
            validdigs[:] = saveddigs
            remgroupdigs[:] = savedrem

            if steps is None:
                continue

            stepstr = f"s({cell},{dig}"
            for step in steps:
                stepstr += "," + step[0] + "," + step[2:-1]
            stepstr += ")"

            return (True, stepstr, [(cell, saveddigs[cell].replace(dig, ""))])

    return (False, "", [])


def applyrules(rules: str = "*"):
    global grid
    global validdigs
    global remgroupdigs

    # Only possible digit in a cell
    if rules == "*" or "o" in rules:
        for i in range(gridsize[2]):
            if grid[i] == "0" and len(validdigs[i]) == 1:
                return (True, f"o({i},{validdigs[i]})", [(i, validdigs[i])])

    # Only possible place for a digit in its region
    if rules == "*" or "r" in rules:
        for region, region_cells in enumerate(groupcells):
            for dig in remgroupdigs[region]:
                possible = [cell for cell in region_cells
                            if grid[cell] == "0" and dig in validdigs[cell]]
                if len(possible) == 1:
                    cell = possible[0]
                    return (True, f"r({cell},{dig})", [(cell, dig)])


    # Candidate cells sharing a digit block that digit from their common neighbors
    if rules == "*" or "b" in rules:
        for region, region_cells in enumerate(groupcells):
            region_size = len(region_cells)
            region_digs = "123456789"[:region_size]

            for dig in region_digs:
                possible = [cell for cell in region_cells
                            if grid[cell] == "0" and dig in validdigs[cell]]

                if len(possible) < 2:
                    continue

                shared_neighbors = set(getcellneighbors(possible[0]))
                for cell in possible[1:]:
                    shared_neighbors &= set(getcellneighbors(cell))

                changes = []
                for cell in shared_neighbors:
                    if grid[cell] == "0" and cell not in region_cells:
                        if dig in validdigs[cell]:
                            changes.append((cell, validdigs[cell].replace(dig, "")))

                if changes:
                    cellstr = ",".join(str(cell) for cell in possible)
                    return (True, f"b({dig},{cellstr})", changes)

    # Naked subsets: n cells in a region have only the same n possible digits
    if rules == "*" or "n" in rules:
        for region_cells in groupcells:
            region_size = len(region_cells)

            for subset_size in range(2, region_size):
                for subset in combinations("123456789"[:region_size], subset_size):
                    subsetstr = "".join(subset)
                    matching = []

                    for cell in region_cells:
                        if grid[cell] == "0" and len(validdigs[cell]) <= subset_size:
                            if all(dig in subsetstr for dig in validdigs[cell]):
                                matching.append(cell)

                    if len(matching) != subset_size:
                        continue

                    changes = []
                    for cell in region_cells:
                        if cell in matching or grid[cell] != "0":
                            continue
                        (has, _) = strhaschars(validdigs[cell], subsetstr)
                        if has:
                            candidates = validdigs[cell]
                            for dig in subsetstr:
                                candidates = candidates.replace(dig, "")
                            if candidates:
                                changes.append((cell, candidates))

                    if changes:
                        cellstr = ",".join(str(cell) for cell in matching)
                        return (True, f"n({cellstr})", changes)

    # Hidden subsets: n digits occur only in n cells of a region
    if rules == "*" or "p" in rules:
        for region_index, region_cells in enumerate(groupcells):
            region_size = len(region_cells)

            for subset_size in range(2, region_size):
                remaining = remgroupdigs[region_index]
                for subset in combinations(remaining, subset_size):
                    subsetstr = "".join(subset)

                    if any(findpossibledigincells(region_cells, dig) == -1
                           for dig in subsetstr):
                        continue

                    matching = set()
                    for dig in subsetstr:
                        for cell in region_cells:
                            if grid[cell] == "0" and dig in validdigs[cell]:
                                matching.add(cell)

                    if len(matching) != subset_size:
                        continue

                    changes = []
                    for cell in matching:
                        candidates = "".join(dig for dig in validdigs[cell]
                                             if dig in subsetstr)
                        if candidates and candidates != validdigs[cell]:
                            changes.append((cell, candidates))

                    if changes:
                        cellstr = ",".join(str(cell) for cell in sorted(matching))
                        return (True, f"p({cellstr})", changes)

    # Assume a digit and look for a contradiction, only when nothing else works
    if rules == "*" or "s" in rules:
        return applysearch(rules)

    return (False, "", [])


def solvegrid(output: bool = False, outputargs = ["", False, False, False, False, "*", ""]):
    global grid
    global gridsize
    global validdigs
    global remgroupdigs

    start = grid.copy()
    steps = []
    resetgridparams()

    while not gridsolved():
        (success, dostep, changes) = applyrules(outputargs[5])

        if not success:
            if outputargs[3]:
                print("Failed to solve sudoku:", ("\n" if outputargs[4] else " "), getgridstr(start, outputargs[4]), sep="")
            return 1

        steps.append(dostep)

        for change in changes:

            if len(change[1]) == 1:
                grid[change[0]] = change[1]

                updategridparams(change[0])

            else:
                validdigs[change[0]] = change[1]

    if not verifysolution(grid):
        print("ERROR")
        exit(1)

    if not filtergrid(outputargs[6], steps, start, gridsize):
        return grid

    if output:
        if outputargs[0] == "":
            if outputargs[2]:
                print(getgridstr(start, outputargs[4], True, True) + (" " if not outputargs[4] else "\n"), end="")

            print(getgridstr(grid, outputargs[4]), end="")

            if outputargs[1]:
                for step in steps:
                    print((" " if not outputargs[4] else "") + step, end="")
            print("")
        else:
            with open(outputargs[0], "a") as file:
                if outputargs[2]:
                    file.write(getgridstr(start, outputargs[4], True, True) + (" " if not outputargs[4] else "\n"))

                file.write(getgridstr(grid, outputargs[4]))

                if outputargs[1]:
                    for step in steps:
                        file.write((" " if not outputargs[4] else "") + step)
                file.write("\n")

    return grid

if __name__ == "__main__":
    def main():
        global grid

        args = sys.argv[1:]

        if not args:
            printhelp()
            return 0

        mainarg = ""

        outputfile = ""
        outputsteps = False
        outputstart = False
        formatboards = False
        allowedrules = allrules
        solutionfilter = ""

        skipnext = False

        for i in range(0, len(args)):
            if skipnext:
                skipnext = False
                continue
            arg = args[i]

            if arg == "--output":
                if i == len(args):
                    print("Invalid syntax: --output requires file")
                    return 1

                outputfile = args[i + 1]
                skipnext = True
            elif arg == "--steps":
                outputsteps = True
            elif arg == "--start":
                outputstart = True
            elif arg == "--format":
                formatboards = True
            elif arg == "--allow":
                if i == len(args):
                    print("Invalid syntax: --allow requires ruleset")
                    return 1

                allowedrules = args[i + 1]
                skipnext = True
            elif arg == "--disallow":
                if i == len(args):
                    print("Invalid syntax: --disallow requires ruleset")
                    return 1

                for c in args[i + 1]:
                    allowedrules = allowedrules.replace(c, "")
                skipnext = True
            elif arg == "-h" or arg == "--help":
                printhelp()
                return 0
            elif arg == "--rules":
                printrules()
                return 0
            elif arg == "--filter":
                if i == len(args):
                    print("Invalid syntax: --filter requires an argument")
                    return 1

                solutionfilter = args[i+1]
                skipnext = True
            else:
                mainarg = arg.rstrip()
                break


        if allowedrules == allrules:
            allowedrules = "*"


        if os.path.isfile(mainarg):
            with open(mainarg, "r") as file:
                for line in file:

                    setgrid(line.rstrip())
                    if not validategrid(False):
                        continue

                    solvegrid(True, [outputfile, outputsteps, outputstart, False, formatboards, allowedrules, solutionfilter])

        else:
            setgrid(mainarg)
            if not validategrid(True):
                print("Couldn't parse ", mainarg)
                print("Invalid filename or grid")
                return 1

            solvegrid(True, [outputfile, outputsteps, outputstart, False, formatboards, allowedrules, solutionfilter])




if __name__ == "__main__":
    main()