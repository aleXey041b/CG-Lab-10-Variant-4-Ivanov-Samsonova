import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from math import isfinite

WIDTH, HEIGHT = 410, 300
BEZIER = "Квадратичная кривая Безье"
CHAIKIN = "Кривая Чайкина"
GRAY = (150, 150, 150)
ORANGE = (184, 96, 42)
BLUE = (20, 105, 184)

def interpolate(a, b, t):
    return tuple((1 - t) * x + t * y for x, y in zip(a, b))

def quadratic_segments(points):
    segments = []
    for i in range(1, len(points) - 1):
        a = points[0] if i == 1 else interpolate(points[i - 1], points[i], 0.5)
        c = points[-1] if i == len(points) - 2 else interpolate(points[i], points[i + 1], 0.5)
        segments.append((a, points[i], c))
    return segments

def split_bezier(segment, t):
    a, b, c = segment
    q = interpolate(a, b, t)
    r = interpolate(b, c, t)
    s = interpolate(q, r, t)
    return (a, q, s), (s, r, c)

def bezier_steps(points, t, count):
    steps = [quadratic_segments(points)]
    for _ in range(count):
        steps.append([part for segment in steps[-1] for part in split_bezier(segment, t)])
    return steps

def chaikin_steps(points, count):
    steps = [points]
    for _ in range(count):
        steps.append([interpolate(a, b, t)
                      for a, b in zip(steps[-1], steps[-1][1:])
                      for t in (0.25, 0.75)])
    return steps

def mapping(points):
    xs, ys = zip(*points)
    sx, sy = max(xs) - min(xs), max(ys) - min(ys)
    scale = min((WIDTH - 44) / max(sx, 1), (HEIGHT - 44) / max(sy, 1))
    ox = (WIDTH - sx * scale) / 2
    oy = (HEIGHT - sy * scale) / 2
    left, top = min(xs), min(ys)
    return lambda p: (round(ox + (p[0] - left) * scale),
                      round(oy + (p[1] - top) * scale))

class Raster:
    def __init__(self):
        self.data = bytearray([255]) * (WIDTH * HEIGHT * 3)

    def pixel(self, x, y, color):
        if 0 <= x < WIDTH and 0 <= y < HEIGHT:
            i = (y * WIDTH + x) * 3
            self.data[i:i + 3] = bytes(color)

    def line(self, a, b, color):
        x, y = a
        x2, y2 = b
        dx, dy = abs(x2 - x), -abs(y2 - y)
        sx, sy = (1 if x < x2 else -1), (1 if y < y2 else -1)
        error = dx + dy
        while True:
            self.pixel(x, y, color)
            if (x, y) == (x2, y2):
                break
            e = 2 * error
            if e >= dy:
                error += dy
                x += sx
            if e <= dx:
                error += dx
                y += sy

    def polyline(self, points, color):
        for a, b in zip(points, points[1:]):
            self.line(a, b, color)

    def vertices(self, points, color, radius):
        for x, y in points:
            for dy in range(-radius, radius + 1):
                for dx in range(-radius, radius + 1):
                    if dx * dx + dy * dy <= radius * radius:
                        self.pixel(x + dx, y + dy, color)

    def ppm(self):
        return f"P6\n{WIDTH} {HEIGHT}\n255\n".encode() + self.data


def render(points, current, method, original=True, refined=True):
    to_pixel = mapping(points)
    source = Raster()
    result = Raster()
    base = list(map(to_pixel, points))
    source.polyline(base, GRAY)
    if original:
        source.vertices(base, GRAY, 3)
        result.polyline(base, GRAY)
        result.vertices(base, GRAY, 3)
    if method == BEZIER:
        polygons = [list(map(to_pixel, segment)) for segment in current]
        curve = [p[0] for p in polygons] + [polygons[-1][-1]]
    else:
        curve = list(map(to_pixel, current))
        polygons = [curve]
    if refined:
        for polygon in polygons:
            result.polyline(polygon, ORANGE)
            result.vertices(polygon, ORANGE, 2)
    result.polyline(curve, BLUE)
    return source, result

class CGLab10:
    def __init__(self, root):
        root.title("Построение кривых")
        root.resizable(False, False)
        toolbar = ttk.Frame(root, padding=8)
        toolbar.pack(fill=tk.X)
        self.method = ttk.Combobox(toolbar, state="readonly", width=29, values=(BEZIER, CHAIKIN))
        self.method.current(0)
        self.method.pack(side=tk.LEFT, padx=(0, 10))
        ttk.Label(toolbar, text="Параметр t").pack(side=tk.LEFT)
        self.parameter = ttk.Entry(toolbar, width=6)
        self.parameter.insert(0, "0.5")
        self.parameter.pack(side=tk.LEFT, padx=(3, 10))
        ttk.Label(toolbar, text="Разбиений").pack(side=tk.LEFT)
        self.count = ttk.Entry(toolbar, width=6)
        self.count.insert(0, "5")
        self.count.pack(side=tk.LEFT, padx=(3, 10))
        ttk.Button(toolbar, text="Построить", command=self.build).pack(side=tk.LEFT)
        self.method.bind("<<ComboboxSelected>>", self.method_changed)

        editor = ttk.Frame(root, padding=(8, 0, 8, 6))
        editor.pack(fill=tk.X)
        ttk.Label(editor, text="Координаты контрольных вершин: x y (по одной вершине в строке)").pack(anchor="w")
        self.coordinates = tk.Text(editor, height=6, width=36)
        self.coordinates.pack(fill=tk.X, pady=(3, 0))
        self.original = tk.BooleanVar(value=True)
        self.refined = tk.BooleanVar(value=True)
        controls = ttk.Frame(root, padding=(8, 0, 8, 6))
        controls.pack(fill=tk.X)
        ttk.Checkbutton(controls, text="Исходный полигон", variable=self.original,
                        command=self.draw).pack(side=tk.LEFT)
        ttk.Checkbutton(controls, text="Уточненные вершины", variable=self.refined,
                        command=self.draw).pack(side=tk.LEFT, padx=8)
        ttk.Button(controls, text="Назад", command=lambda: self.move(-1)).pack(side=tk.LEFT, padx=3)
        ttk.Button(controls, text="Шаг", command=lambda: self.move(1)).pack(side=tk.LEFT, padx=3)
        ttk.Button(controls, text="Сохранить растр", command=self.save).pack(side=tk.LEFT, padx=3)
        panels = ttk.Frame(root, padding=6)
        panels.pack()
        self.canvases = []
        for label in ("Исходный контрольный полигон", "Результат построения"):
            panel = ttk.LabelFrame(panels, text=label, padding=4)
            panel.pack(side=tk.LEFT, padx=4)
            canvas = tk.Canvas(panel, width=WIDTH, height=HEIGHT, bg="white", highlightthickness=0)
            canvas.pack()
            self.canvases.append(canvas)
        self.status = ttk.Label(root, padding=(10, 0, 10, 7))
        self.status.pack(anchor="w")
        self.steps = []
        self.level = 0

    def method_changed(self, event=None):
        self.parameter.configure(state="normal" if self.method.get() == BEZIER else "disabled")
        self.steps = []
        for canvas in self.canvases:
            canvas.delete("all")
        self.status.configure(text="")

    def build(self):
        try:
            points = [tuple(map(float, s.split())) for s in self.coordinates.get("1.0", "end").splitlines() if s.strip()]
            count = int(self.count.get())
            method = self.method.get()
            t = float(self.parameter.get()) if method == BEZIER else 0.25
            if (len(points) < 3 or any(len(p) != 2 or not all(map(isfinite, p)) for p in points)
                    or not 0 <= count <= 10 or not 0 < t < 1):
                raise ValueError
        except ValueError:
            messagebox.showerror("Данные", "Введите не менее трех пар координат, 0–10 разбиений и 0 < t < 1.")
            return
        self.points = points
        self.active_method = method
        self.steps = bezier_steps(points, t, count) if method == BEZIER else chaikin_steps(points, count)
        self.level = 0
        self.draw()

    def move(self, delta):
        if self.steps:
            self.level = max(0, min(len(self.steps) - 1, self.level + delta))
            self.draw()

    def draw(self):
        if not self.steps:
            return
        self.rasters = render(self.points, self.steps[self.level], self.active_method,
                              self.original.get(), self.refined.get())
        self.images = [tk.PhotoImage(data=r.ppm(), format="PPM") for r in self.rasters]
        for canvas, image in zip(self.canvases, self.images):
            canvas.delete("all")
            canvas.create_image(0, 0, image=image, anchor=tk.NW)
        current = self.steps[self.level]
        detail = f"Дуг: {len(current)}, контрольных точек: {2 * len(current) + 1}" if self.active_method == BEZIER else f"Вершин: {len(current)}"
        self.status.configure(text=f"Шаг {self.level} из {len(self.steps) - 1}. {detail}. Синий - кривая, оранжевый - уточнение.")

    def save(self):
        if not self.steps:
            return
        path = filedialog.asksaveasfilename(defaultextension=".png", filetypes=[("PNG", "*.png")])
        if path:
            self.images[-1].write(path, format="png")

if __name__ == "__main__":
    root = tk.Tk()
    CGLab10(root)
    root.mainloop()
