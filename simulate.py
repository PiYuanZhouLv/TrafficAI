import pygame
import glob
import os
import random
import math
from rich.progress import Progress
pygame.init()

class Assets:
    def __init__(self, path) -> None:
        assets = glob.glob('*.png', root_dir=path)
        self.d = {}
        self.l = []
        for a in assets:
            asset = pygame.image.load(os.path.join(path, a)).convert_alpha()
            self.d[a[:-4]] = asset
            self.l.append(asset)
        self.__dict__.update(self.d)
    def random(self):
        return random.sample(self.l, 1)

class Car:
    img = ... # get a random one in the images/cars
    id_ = ... # get from the Cross
    start = ... # random get one from ['n', 'e', 's', 'w']
    purpose = ... # random get one from ['l', 'f', 'r']
    released = ... # is this car released by the traffic light
    tick_counter = ...
    removed = ...
    checked = ...
    waiting_after = None
    driving_after = None
    waiting_before = None
    driving_before = None
    road = ...
    light = ...
    is_running = ...
    czci = ...
    czr = ...
    def __init__(self, id_, assets) -> None:
        self.img = pygame.transform.scale_by(assets.random()[0], 0.8).convert_alpha() if assets else None
        self.id_ = id_
        self.start = random.sample(['N', 'E', 'W', 'S'], k=1)[0]
        self.purpose = random.sample(['L', 'F', 'R'], k=1)[0]
        self.released = False
        self.is_running = False
        self.removed = False
        self.waiting_for = None
        self.before_release = 0
    def tick(self, cross):
        if not self.released:
            self.before_release += 1
            if self.before_release > 600 and self.before_release % 180 == 0:
                cross.sub_score(2, '车辆等待信号灯过久')
        self.checked = False
        if self.tick_counter < {'L': -50}.get(self.purpose, -30):
            dist = {'L': 118}.get(self.purpose, 78) if not self.waiting_after else self.waiting_after.tick_counter - self.tick_counter
        else:
            dist = {'L': 118}.get(self.purpose, 78) if not self.driving_after else self.driving_after.tick_counter - self.tick_counter
        if (self.is_running and dist >= {'L': 100}.get(self.purpose, 60)) or dist >= {'L': 118}.get(self.purpose, 78):
            if (self.tick_counter == {'L': -50}.get(self.purpose, -30) and self.able_to_be_release) or self.tick_counter != {'L': -50}.get(self.purpose, -30):
                czi = self.czci.get(self.tick_counter, None)
                if not czi or cross.conflict_zones[czi].check_in(self):
                    if self.tick_counter == {'L': -50}.get(self.purpose, -30):
                        self.released = True
                    self.tick_counter += 1
                    self.is_running = True
                    self.waiting_for = None
                    czo = self.czr.get(self.tick_counter, None)
                    if czo:
                        cross.conflict_zones[czo].release(self)
                    if self.tick_counter == {'L': -49, 'F': -29, 'R': -29}[self.purpose]:
                        cross.cars_by_sr[self.start+{'L': 'L', 'F':'R', 'R':'R'}[self.purpose]].pop(0)
                    if self.tick_counter == {'L': -49, 'F': -29, 'R': -29}[self.purpose]:
                        self.road.rmv_count()
                    if self.tick_counter == {'L': 230, 'F': 150, 'R': 90}[self.purpose]:
                        cross.add_score(10, '车辆到达目的地')
                    if self.tick_counter == {'L': 330, 'F': 210, 'R': 150}[self.purpose]:
                        cross.remove_car(self)
                    return
                self.waiting_for = cross.conflict_zones[czi]
            else:
                self.waiting_for = None
        else:
            self.waiting_for = self.waiting_after if self.tick_counter < {'L': -50}.get(self.purpose, -30) else self.driving_after
        self.is_running = False
    def check_dead_lock(self, cross):
        if not self.waiting_for or self.checked:
            return
        checked = [self]
        checking = self
        dead_lock = False
        while checking.waiting_for and ((type(checking)==Car and not checking.removed and (not checking.checked or checking in checked)) or (type(checking)==ConflictZone)):
            checking = checking.waiting_for
            if checking in checked:
                dead_lock = True
                break
            if type(checking) == Car:
                checking.checked = True
                checked.append(checking)
        if dead_lock and len(checked) > 1:
            dlo = checking
            dead_lock_count = 0
            while checking.waiting_for:
                dead_lock_count += 1
                if type(checking) == Car:
                    cross.remove_car(checking)
                    checking = checking.waiting_for
                else:
                    car = checking.locked_by
                    new_checking = checking.waiting_for
                    checking.release(car)
                    checking = new_checking
                if checking == dlo:
                    break
            cross.sub_score(dead_lock_count*10, '车辆死锁')
    @property
    def able_to_be_release(self):
        return self.released or getattr(self.light, f'{ {"L": "l", "F": "r", "R": "r"}[self.purpose]}_status') != 'R'
    def render(self, scr):
        if self.tick_counter <= {'L': -150}.get(self.purpose, -90):
            return
        theta = {'S': 0, 'E': 90, 'N': 180, 'W': 270}[self.start]
        if self.purpose == 'R':
            if self.tick_counter <= 0:
                center = (250, int(200 + 10/3*self.tick_counter))
            elif self.tick_counter < 60:
                center = (int(200 + 50 * math.cos(1.5 * self.tick_counter/360*2*math.pi)),
                          int(200 + 50 * math.sin(1.5 * self.tick_counter/360*2*math.pi)))
                theta -= 1.5 * self.tick_counter
            else:
                center = (int(400 - 10/3*self.tick_counter), 250)
                theta -= 90
            new_img = pygame.transform.rotate(self.img, theta % 360)
            rect = new_img.get_rect(center={'N': lambda x: x, 'W': lambda x: (x[1], 800-x[0]),
                                            'S': lambda x: (800-x[0], 800-x[1]),
                                            'E': lambda x: (800-x[1], x[0])}[self.start](center))
            scr.blit(new_img, rect)
            if not self.released and self.before_release > 600:
                Cross.add_text(scr, '!', rect.center, 30, 'red')
        elif self.purpose == 'F':
            center = (250, int(200 + 10/3*self.tick_counter))
            new_img = pygame.transform.rotate(self.img, theta % 360)
            rect = new_img.get_rect(center={'N': lambda x: x, 'W': lambda x: (x[1], 800-x[0]),
                                            'S': lambda x: (800-x[0], 800-x[1]),
                                            'E': lambda x: (800-x[1], x[0])}[self.start](center))
            scr.blit(new_img, rect)
            if not self.released and self.before_release > 600:
                Cross.add_text(scr, '!', rect.center, 30, 'red')
        else:
            if self.tick_counter <= 0:
                center = (200 + 2*self.tick_counter, 450)
            elif self.tick_counter < 180:
                center = (int(200 + 250 * math.sin(0.5*self.tick_counter/360*2*math.pi)),
                          int(200 + 250 * math.cos(0.5*self.tick_counter/360*2*math.pi)))
                theta += 0.5 * self.tick_counter
            else:
                center = (450, 560 - 2*self.tick_counter)
                theta += 90
            new_img = pygame.transform.rotate(self.img, theta % 360)
            rect = new_img.get_rect(center={'W': lambda x: x, 'S': lambda x: (x[1], 800-x[0]),
                                            'E': lambda x: (800-x[0], 800-x[1]),
                                            'N': lambda x: (800-x[1], x[0])}[self.start](center))
            scr.blit(new_img, rect)
            if not self.released and self.before_release > 600:
                Cross.add_text(scr, '!', rect.center, 30, 'red')
        # if self.id_ == 0:
        #     print(center, theta, self.tick_counter)


class TrafficLight:
    l_status = ... # the left light, one of ['r', 'y', 'g'], default 'r'
    r_status = ... # like the one above but is for forward or right instead
    l_ycount = ... # the left light yellow count
    r_ycount = ... # the right light yellow count
    position = ... # one of ['n', 'e', 's', 'w']
    rect = ...
    def __init__(self, d, assets) -> None:
        self.l_status = self.r_status = 'R'
        self.l_ycount = self.r_ycount = 0
        self.position = d
        if assets:
            if d != 'S':
                self.assets = {k: pygame.transform.rotate(v, {"N": 180, "E": 90, "W": 270}[d]).convert_alpha() for k, v in assets.d.items()}
            else:
                self.assets = assets.d
            self.rect = self.assets['RR'].get_rect(center={'N': (300, 250), 'E': (550, 300), 'W': (250, 500), 'S': (500, 550)}[d])
        else:
            self.assets = None
    def tick(self, cross):
        self.l_ycount -= (self.l_ycount != 0)
        self.r_ycount -= (self.r_ycount != 0)
        if not self.l_ycount and self.l_status == 'Y':
            self.l_status = 'R'
        if not self.r_ycount and self.r_status == 'Y':
            self.r_status = 'R'
    def change(self, left, right):
        if self.l_status != 'Y':
            if left in (True, False):
                if left:
                    if self.l_status == 'G':
                        self.l_status = 'Y'
                        self.l_ycount = 60
                    else:
                        self.l_status = 'G'
            else:
                if left == 'green' and self.l_status != 'G':
                    self.l_status = 'G'
                elif left == 'red' and self.l_status != 'R':
                    self.l_status = 'Y'
                    self.l_ycount = 60
        if self.r_status != 'Y':
            if right in (True, False):
                if right:
                    if self.r_status == 'G':
                        self.r_status = 'Y'
                        self.r_ycount = 60
                    else:
                        self.r_status = 'G'
            else:
                if right == 'green' and self.r_status != 'G':
                    self.r_status = 'G'
                elif right == 'red' and self.r_status != 'R':
                    self.r_status = 'Y'
                    self.r_ycount = 60
    def render(self, scr):
        scr.blit(self.assets[self.l_status+self.r_status], self.rect)

class Road:
    car_count = ...
    position = ...
    def __init__(self, d) -> None:
        self.car_count = 0
        self.position = d
    def tick(self, cross):
        if self.car_count > 5:
            cross.sub_score(2*(self.car_count-5), 'Road囤积车辆过多')
    def add_count(self):
        self.car_count += 1
    def rmv_count(self):
        self.car_count -= 1
    def render(self, scr):
        if self.car_count:
            Cross.add_text(scr, str(self.car_count), {'NL': (350, 50), 'NR': (250, 50), 'WL': (50, 450), 'WR': (50, 550),
                                                      'SL': (450, 750), 'SR': (550, 750), 'EL': (750, 350), 'ER': (750, 250)}[self.position], 60, 'white', 'blue', (40, 40))

class ConflictZone:
    name = ... # one of ['en', 'e', 'es', 'n', 's', 'wn', 'ws', 'w', 'cn', 'ce', 'cs', 'cw']
    locked_by = ... # who lock the zone
    is_locked = ... # is this zone locked by someone
    queue = ... # the waiting list
    count = ...
    def __init__(self, d) -> None:
        self.name = d
        self.locked_by = None
        self.is_locked = False
        self.queue = []
        self.count = 0
    def tick(self, cross):
        if self.locked_by and self.locked_by.removed:
            self.release(self.locked_by)
        self.queue = [car for car in self.queue if (car.able_to_be_release and not car.removed)]
        if self.queue:
            self.count += 1
            if self.count % 60 == 0:
                cross.sub_score(2, 'Conflict Zone 有车滞留')
        else:
            self.count = 0
    def check_in(self, car):
        if not self.is_locked:
            if not self.queue:
                self.is_locked = True
                self.locked_by = car
                return True
            elif self.queue[0] == car:
                self.is_locked = True
                self.locked_by = car
                self.queue.remove(car)
                return True
        elif self.locked_by.start == car.start and self.locked_by.purpose == car.purpose:
            self.is_locked = True
            self.locked_by = car
            return True
        else:
            if car not in self.queue:
                self.queue.append(car)
            return False
    def release(self, car):
        if car == self.locked_by:
            self.locked_by = None
            self.is_locked = False
    @property
    def waiting_for(self):
        return self.locked_by

class Cross:
    cars_by_id = ...
    cars_by_sr = ...
    cars_by_sp = ...
    car_count = ...
    lights = ...
    conflict_zones = ...
    tick_left = ...
    score = ...
    screen = ...
    record = ...
    action_function = ...
    reward = ...
    def __init__(self, action_by, screen, record=False) -> None:
        self.action_function = None if action_by == 'player' else action_by
        self.screen = screen
        if screen:
            self.car_assets = Assets('images/cars')
            self.light_assets = Assets('images/lights')
        else:
            self.car_assets = self.light_assets = None
        self.record = record
        self.lights = {}
        self.roads = {}
        for d in "NESW":
            self.lights[d] = TrafficLight(d, self.light_assets)
        for d in ['NL', 'NR', 'EL', 'ER', 'WL', 'WR', 'SL', 'SR']:
            self.roads[d] = Road(d)
        self.conflict_zones = {
            d: ConflictZone(d) for d in ['EN', 'EI', 'EO', 'ES', 'NI', 'NO', 'SI', 'SO', 'WN', 'WS', 'WI', 'WO', 'CN', 'CE', 'CS', 'CW']
        }
        self.cars_by_id = {}
        self.cars_by_sr = {sr: [] for sr in ['NL', 'NR', 'EL', 'ER', 'WL', 'WR', 'SL', 'SR']}
        self.cars_by_sp = {sp: [] for sp in ['NL', 'NF', 'NR', 'EL', 'EF', 'ER', 'WL', 'WF', 'WR', 'SL', 'SF', 'SR']}
        self.car_count = 0
        self.tick_left = (120 + 5) * 60
        self.score = 0
        self.reward = 0
        self.score_detail = {}
    def step(self, action):
        self.lights['N'].change(*action[0:2])
        self.lights['E'].change(*action[2:4])
        self.lights['W'].change(*action[4:6])
        self.lights['S'].change(*action[6:8])
        self.tick_left -= 1
        self.reward = 0
        self.log = []
        if self.tick_left > 120 * 60:
            if self.tick_left % 30 == 0:
                self.add_car()
            [tl.tick(self) for tl in list(self.lights.values())]
        elif self.tick_left >= 0:
            if self.tick_left > 91 * 60:
                if len(self.cars_by_id) <= 5:
                    self.add_car()
            elif self.tick_left > 61 * 60:
                if len(self.cars_by_id) <= 10:
                    self.add_car()
            elif self.tick_left > 31 * 60:
                if len(self.cars_by_id) <= 15:
                    self.add_car()
            else:
                if len(self.cars_by_id) <= 20:
                    self.add_car()
            [tl.tick(self) for tl in list(self.lights.values())]
            [cz.tick(self) for cz in list(self.conflict_zones.values())]
            [car.tick(self) for car in list(self.cars_by_id.values())]
            if self.tick_left % 60 == 0:
                [r.tick(self) for r in self.roads.values()]
                [car.check_dead_lock(self) for car in list(self.cars_by_id.values())]
    @staticmethod
    def add_text(surface: pygame.Surface, text_, center, f_size, color_='white', bgc=None, bgs=None, font=None, bold=False, italic=False):
        font = pygame.font.SysFont(font, f_size, bold, italic)
        text_surface = font.render(text_, True, color_)
        text_rect = text_surface.get_rect(center=center)
        if bgc:
            if bgs:
                bgr = pygame.Rect(0, 0, *bgs)
                bgr.center = center
            else:
                bgr = text_rect
            pygame.draw.rect(surface, bgc, bgr)
        surface.blit(text_surface, text_rect)
    def main_event(self):
        if self.screen:
            bg = pygame.image.load('images/background.png')
            ctick = pygame.time.Clock().tick
            scr = pygame.Surface((800, 800))
        else:
            ctick = lambda _: None
        if self.record:
            self.rewards = []
            self.states = [self.get_situation()]
        while True:
            ctick(60)
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return
                elif event.type == pygame.KEYDOWN and not self.action_function and self.tick_left > 0:
                    if event.key == pygame.K_q:
                        self.lights['N'].change(False, True)
                    if event.key == pygame.K_w:
                        self.lights['N'].change(True, False)
                    if event.key == pygame.K_e:
                        self.lights['E'].change(False, True)
                    if event.key == pygame.K_d:
                        self.lights['E'].change(True, False)
                    if event.key == pygame.K_c:
                        self.lights['S'].change(False, True)
                    if event.key == pygame.K_x:
                        self.lights['S'].change(True, False)
                    if event.key == pygame.K_z:
                        self.lights['W'].change(False, True)
                    if event.key == pygame.K_a:
                        self.lights['W'].change(True, False)
            if self.action_function and self.tick_left > 0:
                action = self.action_function(self.get_situation())
                self.lights['N'].change(*action[0:2])
                self.lights['E'].change(*action[2:4])
                self.lights['W'].change(*action[4:6])
                self.lights['S'].change(*action[6:8])
            self.tick_left -= 1
            self.reward = 0
            self.log = []
            if self.screen:
                scr.fill((0, 0, 0))
                scr.blit(bg, (0, 0))
            if self.tick_left > 120 * 60:
                if self.tick_left % 30 == 0:
                    self.add_car()
                [tl.tick(self) for tl in list(self.lights.values())]
                if self.screen:
                    [car.render(scr) for car in list(self.cars_by_id.values())]
                    [rd.render(scr) for rd in list(self.roads.values())]
                    [tl.render(scr) for tl in list(self.lights.values())]
                frame_before_start = (120 + 5) * 60 - self.tick_left
                text = ['Ready?', 'Ready?', '3', '2', '1'][frame_before_start // 60]
                color = ['red', 'red', (255, 165, 0), 'yellow', 'lightgreen'][frame_before_start // 60]
                if self.screen:
                    self.add_text(scr, text, (400, 400), 80, color, bold=True)
                    self.add_text(scr, 'TIME', (100, 50), 60, 'white' if self.tick_left >= 30 * 60 else 'red')
                    self.add_text(scr, str(min(120, self.tick_left // 60)), (100, 150), 60, 'white' if self.tick_left >= 30 * 60 else 'red')
                    self.add_text(scr, 'SCORE', (700, 50), 60, 'white')
                    self.add_text(scr, str(self.score), (700, 150), 60, 'white')
                    self.screen.blit(pygame.transform.scale(scr, (600, 600)), (0, 0))
                    pygame.display.flip()
            elif self.tick_left >= 0:
                if self.tick_left > 91 * 60:
                    if len(self.cars_by_id) <= 5:
                        self.add_car()
                elif self.tick_left > 61 * 60:
                    if len(self.cars_by_id) <= 10:
                        self.add_car()
                elif self.tick_left > 31 * 60:
                    if len(self.cars_by_id) <= 15:
                        self.add_car()
                else:
                    if len(self.cars_by_id) <= 20:
                        self.add_car()
                [tl.tick(self) for tl in list(self.lights.values())]
                [cz.tick(self) for cz in list(self.conflict_zones.values())]
                [car.tick(self) for car in list(self.cars_by_id.values())]
                if self.tick_left % 60 == 0:
                    [car.check_dead_lock(self) for car in list(self.cars_by_id.values())]
                    [r.tick(self) for r in self.roads.values()]
                if self.screen:
                    [car.render(scr) for car in list(self.cars_by_id.values())]
                    [rd.render(scr) for rd in list(self.roads.values())]
                    [tl.render(scr) for tl in list(self.lights.values())]
                if self.screen:
                    if self.tick_left >= 119 * 60:
                        self.add_text(scr, 'GO!', (400, 400), 80, 'green', bold=True)
                    self.add_text(scr, 'TIME', (100, 50), 60, 'white' if self.tick_left >= 30 * 60 else 'red')
                    self.add_text(scr, str(min(120, self.tick_left // 60)), (100, 150), 60, 'white' if self.tick_left >= 30 * 60 else 'red')
                    self.add_text(scr, 'SCORE', (700, 50), 60, 'white')
                    self.add_text(scr, str(self.score), (700, 150), 60, 'white')
                    self.screen.blit(pygame.transform.scale(scr, (600, 600)), (0, 0))
                    pygame.display.flip()
            else:
                if self.screen:
                    [car.render(scr) for car in list(self.cars_by_id.values())]
                    self.add_text(scr, 'TIME IS UP', (400, 400), 80, 'red', 'black')
                    self.add_text(scr, f'Your final score is: {self.score}', (400, 500), 50, 'green', 'black')
                    self.screen.blit(pygame.transform.scale(scr, (600, 600)), (0, 0))
                    pygame.display.flip()
                else:
                    return
            if self.tick_left >= 0 and self.record:
                self.rewards.append(self.reward)
                self.states.append(self.get_situation())
                pygame.image.save(scr, f'save/{7499-self.tick_left}.png')
    def add_score(self, s, reason):
        self.score += s
        self.reward += s
        self.score_detail[reason] = self.score_detail.get(reason, 0) + s
        self.log.append((reason, s))
    def sub_score(self, s, reason):
        if reason in ('车辆等待信号灯过久', 'Road囤积车辆过多'):
            return
        self.score -= s
        self.reward -= s
        self.score_detail[reason] = self.score_detail.get(reason, 0) - s
        self.log.append((reason, -s))
    def get_situation(self):
        rtn = []
        for d in 'NEWS':
            rtn.append(int(self.lights[d].l_status != 'R'))
            rtn.append(int(self.lights[d].r_status != 'R'))
        for rd in ['NL', 'NR', 'EL', 'ER', 'WL', 'WR', 'SL', 'SR']:
            rtn.append(self.roads[rd].car_count)
        for cz in ['EN', 'EI', 'EO', 'ES', 'NI', 'NO', 'SI', 'SO', 'WN', 'WS', 'WI', 'WO', 'CN', 'CE', 'CS', 'CW']:
            rtn.append(int(self.conflict_zones[cz].is_locked))
        return rtn
    def add_car(self):
        new_car = Car(self.car_count, self.car_assets)
        self.cars_by_id[self.car_count] = new_car
        new_car.light = self.lights[new_car.start]
        if self.cars_by_sp[new_car.start+new_car.purpose]:
            new_car.driving_after = self.cars_by_sp[new_car.start+new_car.purpose][-1]
            new_car.driving_after.driving_before = new_car
        else:
            new_car.driving_after = None
        self.cars_by_sp[new_car.start+new_car.purpose].append(new_car)
        if self.cars_by_sr[new_car.start+{'L': 'L', 'F':'R', 'R':'R'}[new_car.purpose]]:
            new_car.waiting_after = self.cars_by_sr[new_car.start+{'L': 'L', 'F':'R', 'R':'R'}[new_car.purpose]][-1]
            new_car.tick_counter = new_car.waiting_after.tick_counter - (100 if new_car.purpose == 'L' else 60)
            new_car.waiting_after.waiting_before = new_car
        else:
            new_car.waiting_after = None
            new_car.tick_counter = -150 if new_car.purpose == 'L' else -90
        self.cars_by_sr[new_car.start+{'L': 'L', 'F':'R', 'R':'R'}[new_car.purpose]].append(new_car)
        new_car.road = self.roads[new_car.start+{'L': 'L', 'F':'R', 'R':'R'}[new_car.purpose]]
        new_car.road.add_count()
        new_car.czci = {
            'N':{
                'L': {-50: 'NO', -1: 'CN', 31: 'CW', 82: 'WI'},
                'F': {-30: 'EN', 2: 'EI', 28: 'EO', 60: 'ES'},
                'R': {-30: 'EN'}
            },
            'E':{
                'L': {-50: 'WO', -1: 'CW', 31: 'CS', 82: 'SI'},
                'F': {-30: 'WN', 2: 'NI', 28: 'NO', 60: 'EN'},
                'R': {-30: 'WN'}
            },
            'S':{
                'L': {-50: 'SO', -1: 'CS', 31: 'CE', 82: 'EI'},
                'F': {-30: 'WS', 2: 'WI', 28: 'WO', 60: 'WN'},
                'R': {-30: 'WS'}
            },
            'W':{
                'L': {-50: 'EO', -1: 'CE', 31: 'CN', 82: 'NI'},
                'F': {-30: 'ES', 2: 'SI', 28: 'SO', 60: 'WS'},
                'R': {-30: 'ES'}
            }
        }[new_car.start][new_car.purpose]
        new_car.czr = {
            'N':{
                'L': {98: 'NO', 149: 'CN', 181: 'CW', 232: 'WI'},
                'F': {60: 'EN', 92: 'EI', 118: 'EO', 150: 'ES'},
                'R': {90: 'EN'}
            },
            'E':{
                'L': {98: 'WO', 149: 'CW', 181: 'CS', 232: 'SI'},
                'F': {60: 'WN', 92: 'NI', 118: 'NO', 150: 'EN'},
                'R': {90: 'WN'}
            },
            'S':{
                'L': {98: 'SO', 149: 'CS', 181: 'CE', 232: 'EI'},
                'F': {60: 'WS', 92: 'WI', 118: 'WO', 150: 'WN'},
                'R': {90: 'WS'}
            },
            'W':{
                'L': {98: 'EO', 149: 'CE', 181: 'CN', 232: 'NI'},
                'F': {60: 'ES', 92: 'SI', 118: 'SO', 150: 'WS'},
                'R': {90: 'ES'}
            }
        }[new_car.start][new_car.purpose]
        self.car_count += 1
    def remove_car(self, car):
        if car.removed:
            return
        car.removed = True
        if car.waiting_before:
            car.waiting_before.waiting_after = None
        if car.driving_before:
            car.driving_before.driving_after = None
        self.cars_by_id.pop(car.id_)
        self.cars_by_sp[car.start+car.purpose].pop(0)

class SupportEnv:
    def __init__(self) -> None:
        self.game = None
    def reset(self):
        self.game = Cross(None, None)
        return self.game.get_situation()
    def step(self, action):
        self.game.step(action)
        return self.game.get_situation(), self.game.reward, self.game.tick_left <= 0, self.game.log

if __name__ == '__main__':
    print('1: play')
    print('2: summon all green')
    print('3: green play')
    print('4: summon ai play')
    print('5: ai play')
    mod = input('Choose mod:')
    if mod == '1':
        screen = pygame.display.set_mode((600, 600))
        pygame.display.set_caption('Traffic Simulater')
        game = Cross('player', screen, False)
        game.main_event()
        with open('player.txt', 'a') as f:
            f.write(f'{game.score}, {game.score_detail.get("车辆到达目的地", 0)}, {game.score_detail.get("Conflict Zone 有车滞留", 0)}, {game.score_detail.get("车辆死锁", 0)}\n')
        pygame.quit()
    elif mod == '2':
        try:
            with open('green.txt') as f:
                fin = len(f.readlines()) - 1
        except:
            fin = 0
        def acf(_):
            pg.advance(tsk)
            return ('green', 'green', 'green', 'green', 'green', 'green', 'green', 'green')
        with Progress() as pg:
            tskm = pg.add_task('Summoning', total=1000, completed=fin)
            for i in range(fin, 1000):
                tsk = pg.add_task('Gaming', total=(120+5)*60)
                game = Cross(acf, None)
                game.main_event()
                pg.remove_task(tsk)
                pg.advance(tskm)
                with open('green.txt', 'a') as f:
                    f.write(f'{game.score}, {game.score_detail.get("车辆到达目的地", 0)}, {game.score_detail.get("Conflict Zone 有车滞留", 0)}, {game.score_detail.get("车辆死锁", 0)}\n')
    elif mod == '3':
        screen = pygame.display.set_mode((600, 600))
        pygame.display.set_caption('Traffic Simulater')
        game = Cross(lambda _: ('green', 'green', 'green', 'green', 'green', 'green', 'green', 'green'), screen)
        game.main_event()
    elif mod == '4':
        from module import DQN
        import torch
        q = DQN()
        q.load_state_dict(torch.load('DQN.pth'))
        try:
            with open('ai.txt') as f:
                fin = len(f.readlines()) - 1
        except:
            fin = 0
        def acf(obs):
            pg.advance(tsk)
            return q.get_action(obs, 0)[0]
        with Progress() as pg:
            tskm = pg.add_task('Summoning', total=1000, completed=fin)
            for i in range(fin, 1000):
                tsk = pg.add_task('Gaming', total=(120+5)*60)
                game = Cross(acf, None)
                game.main_event()
                pg.remove_task(tsk)
                pg.advance(tskm)
                with open('green.txt', 'a') as f:
                    f.write(f'{game.score}, {game.score_detail.get("车辆到达目的地", 0)}, {game.score_detail.get("Conflict Zone 有车滞留", 0)}, {game.score_detail.get("车辆死锁", 0)}\n')
    elif mod == '5':
        from module import DQN
        import torch
        q = DQN()
        q.load_state_dict(torch.load('DQN.pth'))
        screen = pygame.display.set_mode((600, 600))
        pygame.display.set_caption('Traffic Simulater')
        game = Cross(lambda obs: q.get_action(obs, 0)[0], screen)
        game.main_event()
    elif mod == '6':
        from module import DQN, RUDDER
        import torch
        import matplotlib.pyplot as plt
        import numpy as np
        from PIL import Image
        from matplotlib import rcParams
        rcParams['font.family'] = 'Microsoft YaHei'
        plt.rcParams["figure.figsize"]= [8,2]
        q = DQN()
        q.load_state_dict(torch.load('DQN.pth'))
        rudder = RUDDER()
        rudder.load_state_dict(torch.load('RUDDER.pth'))
        actions = []
        def act(obs):
            name, onehot = q.get_action(obs, 0)
            actions.append(onehot)
            return name
        screen = pygame.display.set_mode((600, 600))
        pygame.display.set_caption('Traffic Simulater')
        game = Cross(act, screen, True)
        game.main_event()
        states = game.states
        rewards = np.array(game.rewards)
        rr = rudder.redistribute_reward(states, actions).detach().numpy().squeeze()
        from rich.progress import Progress
        with Progress() as pro:
            tsk1 = pro.add_task('生成reward图', total=7500)
            for i in range(7500):
                if i < 50:
                    low = 0
                    up = 101
                elif i > (7500-50):
                    low = 7399
                    up = 7500
                else:
                    low = i - 50
                    up = i + 50
                plt.cla()
                plt.plot(np.arange(low, up), rewards[low:up], label='original reward')
                plt.plot(np.arange(low, up), rr[low:up], label='redistributed reward')
                plt.axvline(i, c='r')
                plt.legend()
                plt.draw()
                plt.savefig(f'save/R{i}.png')
                pro.advance(tsk1)
            tsk2 = pro.add_task('合成图片', 7500)
            for i in range(7500):
                i1 = Image.open(f'save/{i}.png')
                i2 = Image.open(f'save/R{i}.png')
                wd = max(i1.size[0], i2.size[1])
                hi = i1.size[1] + i2.size[1]
                imgn = Image.new('RGB', (wd, hi))
                imgn.paste(i1, ((wd - i1.size[0])//2, 0))
                imgn.paste(i2, ((wd - i2.size[0])//2, i1.size[1]))
                imgn.save(f'save/FINAL{i+1}.png')
                pro.advance(tsk2)
