import requests
from bs4 import BeautifulSoup

def print_secret_message(url):

    response = requests.get(url)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    cells = [td.get_text(strip=True) for td in soup.find_all("td")]

    points = []
    i = 3
    while i + 2 < len(cells):
    
        x = int(cells[i])
        ch = cells[i + 1]
        y = int(cells[i + 2])

        points.append((x, y, ch))
        i += 3

    max_x = max(x for x, _, _ in points)
    max_y = max(y for _, y, _ in points)

    grid = [[' '] * (max_x + 1) for _ in range(max_y + 1)]

    for x, y, ch in points:
        grid[y][x] = ch

    for row in grid:
        print("".join(row))


url = "https://docs.google.com/document/d/e/2PACX-1vSvM5gDlNvt7npYHhp_XfsJvuntUhq184By5xO_pA4b_gCWeXb6dM6ZxwN8rE6S4ghUsCj2VKR21oEP/pub"
print_secret_message(url)