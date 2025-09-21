import numpy as np
from BaseEffect import BaseEffect, ColorMode
from scipy.spatial import Voronoi
import networkx as nx
import itertools

FRAMES_PER_CYCLE = 1
NUM_ON_TO_START = 100

class Effect(BaseEffect):
    def __init__(self, points):
        super().__init__(points)
        self.max_fps = 10
        self.color_mode = ColorMode.HSV
        self.voronoi = Voronoi(points)
        self.graph = nx.Graph()

        for i in range(len(points)):
            self.graph.add_node(i)

        for ridge in self.voronoi.ridge_points:
            # Add an edge between these points in the graph
            self.graph.add_edge(ridge[0], ridge[1])

        self.cycle = 0

        for _ in range(NUM_ON_TO_START):
            i = np.random.randint(0, len(self.points))
            self.colors[i] = (0, 0, 1.0)

    def update(self):
        # if self.cycle % FRAMES_PER_CYCLE == 0:
        #     print("adding!")
        #     new_on = np.random.randint(0, len(self.points))
        #     self.colors[new_on] = (0, 0, 1.0)
        # for each point, find its neighbors in the graph, and "spread" the current node's color to them
        # by adding 1/10th of the current node's color to each neighbor
        for node in self.graph.nodes:
            neighbors = list(self.graph.neighbors(node))
            if len(neighbors) == 0:
                continue
            # pick a random neighbor to spread to
            # spreading means taking 1/10th of the current node's color from the current node and adding it to the neighbor
            neighbor = np.random.choice(neighbors)
            diff = self.colors[node] / 10
            self.colors[node] -= diff
            self.colors[neighbor] += diff
            

        # for all points where color brightness is 1, set it to 0
        self.colors[self.colors[:, 2] > 1, 2] = 0

        self.cycle += 1
        self.cycle %= FRAMES_PER_CYCLE
