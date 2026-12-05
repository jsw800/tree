import numpy as np
from BaseEffect import BaseEffect, ColorMode

NUM_SNAKES = 1
NEAREST_N = 30
MAX_LENGTH = 20
MAX_BRIGHTNESS = 0.7
RANDOMNESS = 0.1  # in units of half the tree's width

class Effect(BaseEffect):
    def __init__(self, points):
        super().__init__(points)
        self.color_mode = ColorMode.HSV
        self.max_fps = 12
        # for each point, find the nearest N points to it
        # and store the indices of those points
        self.nearest = np.zeros((len(points), NEAREST_N), dtype=int)
        for i, point in enumerate(points):
            # calculate the distance from each point to every other point
            distances = np.linalg.norm(points - point, axis=1)
            # sort the distances and get the indices of the N smallest distances
            self.nearest[i] = np.argsort(distances)[:NEAREST_N]
        self.colors[:, 1] = 0.9
        self.snakes = [self._init_new_snake() for _ in range(NUM_SNAKES)]

    def update(self):
        # update each snake
        for i, snake in enumerate(self.snakes):
            snake = self._update_snake(snake)
            if len(snake) > MAX_LENGTH:
                snake = snake[1:]
            self.snakes[i] = snake
        self.colors[:, 2] = 0
        # update the colors - the head is bright, the tail is dark (head is the last point in the snake list)
        for snake in self.snakes:
            for i, point_index in enumerate(snake):
                self.colors[point_index, 2] = MAX_BRIGHTNESS * (i / len(snake))
        

    def _init_new_snake(self):
        first_point = np.random.randint(len(self.points))
        second_point = np.random.choice(self.nearest[first_point])
        return [first_point, second_point]
    
    def _update_snake(self, snake):
        # find the nearest point to the head of the snake that is most close to the direction the snake is moving
        head = self.points[snake[-1]]
        tail = self.points[snake[-2]]
        # vector from tail to head
        direction = head - tail
        # normalize the direction vector
        direction /= np.linalg.norm(direction) if np.linalg.norm(direction) != 0 else 0.001
        # find the nearest N points to the head
        nearest = self.nearest[snake[-1]]
        nearest = np.setdiff1d(nearest, snake)
        # find the point with the highest dot product with the direction vector (plus a little randomness)
        dot_products = np.dot(self.points[nearest], direction) + np.random.normal(0, RANDOMNESS * self.unit, len(nearest))
        # find the index of the point with the highest dot product
        next_point_index = nearest[np.argmax(dot_products)]
        # add the new point to the snake
        snake.append(next_point_index)
        
        return snake
