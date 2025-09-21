import numpy as np
import opensimplex
from BaseEffect import BaseEffect, ColorMode
from scipy.spatial import Voronoi, KDTree
import itertools

NUM_POINTS = 4
SCALE = 0.001
SPEED = 0.001

class PointCloud(object):
    def __init__(self, xmin, xmax, ymin, ymax, zmin, zmax):
        self.xmin = xmin
        self.xmax = xmax
        self.ymin = ymin
        self.ymax = ymax
        self.zmin = zmin
        self.zmax = zmax
        # set of random points between xmin, xmax, ymin, ymax, zmin, zmax
        self.points = np.random.rand(NUM_POINTS, 3)
        self.points[:, 0] = self.points[:, 0] * (xmax - xmin) + xmin
        self.points[:, 1] = self.points[:, 1] * (ymax - ymin) + ymin
        self.points[:, 2] = self.points[:, 2] * (zmax - zmin) + zmin
        self.t = 0
        self.velocities = np.zeros((NUM_POINTS, 3))
        self.velocity_multipliers = np.ones((NUM_POINTS, 3))
        self.noise = np.vectorize(opensimplex.noise4)

    def step(self):
        self.velocities = self._velocities(self.t) * self.velocity_multipliers
        self.points += self.velocities

        # if a point goes out of bounds, clip it back in bounds and add a velocity multiplier to make it bounce
        self.velocity_multipliers[self.points[:, 0] <= self.xmin, 0] *= -1
        self.velocity_multipliers[self.points[:, 0] >= self.xmax, 0] *= -1
        self.velocity_multipliers[self.points[:, 1] <= self.ymin, 1] *= -1
        self.velocity_multipliers[self.points[:, 1] >= self.ymax, 1] *= -1
        self.velocity_multipliers[self.points[:, 2] <= self.zmin, 2] *= -1
        self.velocity_multipliers[self.points[:, 2] >= self.zmax, 2] *= -1

        self.points[:, 0] = np.clip(self.points[:, 0], self.xmin, self.xmax)
        self.points[:, 1] = np.clip(self.points[:, 1], self.ymin, self.ymax)
        self.points[:, 2] = np.clip(self.points[:, 2], self.zmin, self.zmax)

        self.t += 0.1

    def _velocities(self, t):
        scaled_x = self.points[:, 0] * SCALE
        scaled_y = self.points[:, 1] * SCALE
        scaled_z = self.points[:, 2] * SCALE
        scaled_t = t * SPEED

        # Generate velocities using OpenSimplex noise for each axis independently
        vx = self.noise(scaled_x, scaled_y, scaled_z, scaled_t)
        vy = self.noise(scaled_x + 100, scaled_y + 100, scaled_z + 100, scaled_t)  # Offset noise for vy
        vz = self.noise(scaled_x + 200, scaled_y + 200, scaled_z + 200, scaled_t)  # Offset noise for vz

        return np.stack((vx, vy, vz), axis=-1)


class Effect(BaseEffect):
    def __init__(self, points):
        super().__init__(points)
        self.max_fps = 15
        self.color_mode = ColorMode.HSV
        self.point_cloud = PointCloud(-2, 2, -2, 2, -1, 3)
        self.colors[:, 1] = 0.9
        self.colors[:, 2] = 0.4

    def update(self):
        try:
            vor = Voronoi(self.point_cloud.points)
            tree = KDTree(self.point_cloud.points)
            _distances, region_indices = tree.query(self.points, k=1)
            hues = region_indices / len(self.point_cloud.points)
            self.colors[:, 0] = hues
        except:
            print("um")
        finally:
            self.point_cloud.step()
