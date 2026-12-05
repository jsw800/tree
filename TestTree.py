import numpy as np
import open3d


class TestTree(object):
    def __init__(self, points):
        self.points = points
        self.pcd = open3d.geometry.PointCloud()
        self.pcd.points = open3d.utility.Vector3dVector(self.points)
        self.vis = open3d.visualization.Visualizer()
        self.vis.create_window()
        self.vis.add_geometry(self.pcd)
        # show axes on visualization
        opt = self.vis.get_render_option()
        opt.show_coordinate_frame = True
        # set before run() so they apply to the first, interactive view too
        opt.point_size = 7.5
        opt.background_color = np.asarray([0.1, 0.1, 0.1])
        self.vis.run()

    def off(self):
        pass

    def render_frame(self, rgb):
        self.pcd.colors = open3d.utility.Vector3dVector(rgb)
        self.vis.update_geometry(self.pcd)
        self.vis.update_renderer()
        self.vis.poll_events()
