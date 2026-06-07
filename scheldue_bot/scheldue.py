from typing import List, Dict
from scheldue_bot.scheldue_data_classes import Lesson, Day, Group
import aiohttp
import asyncio
import threading
from datetime import datetime, date
import time
from abc import ABC, abstractmethod 

class Observer(ABC):
    @classmethod
    def register_as_observer(cls):
        ScheldueGetter.get_instance().register_observer(cls)
    @classmethod
    @abstractmethod
    def updates(cls, changes:Dict[str,List]):
        pass

class Subject(ABC):
    observers: List[Observer] = []
    @abstractmethod
    def register_observer(self, o: Observer):
        pass
    @abstractmethod
    def remove_observer(self, o: Observer):
        pass
    @abstractmethod
    def notify_observers(self, changes):
        pass

# ACCESS POINT TO SCHEDULE DATA
class ScheldueGetter(Subject):
    __schedule: Dict[str,List[Lesson]] = {} #ключ - дата, значени - список уроков
    _instance: "ScheldueGetter" = None
    __thread = None
    __schedule_changes: Dict[str,List] = {} # формат как у scheldue
    __groups: List[Group] = []
    __days: List[Day] = []
    __has_scheldue = False

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.__thread = threading.Thread(target=cls._instance.refresh_timer, daemon=True)#schedule update timer that will end with the main thread
            cls._instance.__thread.start()

            return super().__new__(cls)
        raise TypeError("Повторный вызов конструктора невозможен. Для получения экземпляров используйте статичный метод: ScheldueGetter.get_instance()")
    
    @classmethod
    def get_instance(cls):# call instead of the constructor
        if cls._instance is None:
                cls._instance = cls.__new__(cls)
        return cls._instance
    
    def refresh_timer(self, minuts = 1):
        print("Запуск таймера...")
        async def timer():
            while True:
                await self.refresh_schedule()
                await asyncio.sleep(minuts*60)
                print("Расписание обновлено")
        loop = asyncio.new_event_loop()
        loop.create_task(timer())
        loop.run_forever()

    @property
    def scheldue(self):
        if self.__has_scheldue:
            return self.__schedule
        else:
            while not self.__has_scheldue:
                time.sleep(1)
            return self.__schedule
    @property
    def groups(self):
        self.__refresh_groups()
        return self.__groups
    @property
    def days(self):
        return self.__days
    @groups.setter
    def groups(self, value):
        self.groups = value
    def register_observer(self, o: Observer):
        print(f"Зарегистрирован: {o}")
        if o not in self.observers:
            self.observers.append(o)
    def remove_observer(self, o: Observer):
        if o in self.observers:
            self.observers.remove(o)
    def notify_observers(self, changes:List):
        for o in self.observers:
            o.updates(changes)

    def get_today(self):
        today = date.today()
        formatted_date = f"{today.day}.{today.month}.{today.year}"
        return self.scheldue.get(formatted_date)
        
    async def refresh_schedule(self):
        for v in self.__schedule_changes.values(): # cleaning up old changes
            v.clear()

        async with aiohttp.ClientSession() as session:
            await self.__refresh_days(session)                               # updating days
            lsn_dates = self.__schedule.keys()                               # getting days
            for day in self.__days:
                new_lessons = await self.__get_new_Lessons(day.date, session)# getting every lesson by date
                if day.date in lsn_dates:                                    # if there was already a schedule for that day
                    if self.__schedule[day.date] != new_lessons:             # if the lessons don't match
                        self.__change_schedule(day.date, new_lessons)        # replacing lessons
                else:
                    self.__schedule[day.date] = new_lessons                  # if there was no such day, add lessons
                    self.__schedule_changes[day.date] = new_lessons.copy()   # save the added schedule for the new day

        ScheldueGetter.__has_scheldue = True
        
        for i in self.__schedule_changes.values():
            if i is not []: # if there are changes
                self.notify_observers(self.__schedule_changes)
                break

    def __change_schedule(self, date:str, changed:List): # возвращет разницу расписнаний
        self.__schedule_changes[date].clear() # удаляем прошлые изменения

        if len(self.__schedule[date]) == len(changed):  # изменили
            for i in range(len(changed)):
                if self.__schedule[date][i] != changed[i]:# ищем все измененные записи
                    self.__schedule_changes[date].append(changed[i])
        else:
            if len(self.__schedule[date]) > len(changed):# убавили
                for i in range(len(self.__schedule[date])-len(changed)):
                    self.__schedule_changes[date].append(self.__schedule[date][-(i+1)])# сохраняем все убавленные
                for i in range(len(changed)):
                    if self.__schedule[date][i] != changed[i]:# ищем все измененные записи
                        self.__schedule_changes[date].append(changed[i])

            if len(self.__schedule[date]) < len(changed):# прибавили
                for i in range(len(changed)-len(self.__schedule[date])):
                    self.__schedule_changes[date].append(changed[-(i+1)])# сохраняем все добавленные
                for i in range(len(self.__schedule[date])):
                    if self.__schedule[date][i] != changed[i]:# ищем все измененные записи
                        self.__schedule_changes[date].append(changed[i])
        self.__schedule[date] = changed #  применяем изменения
        
    async def __get_new_Lessons(self, full_date:str, session: aiohttp.ClientSession)->List[Lesson]:# возвращает список уроков на указанный день
        actual_dates = await session.get("https://api.codescript.site/schedule/getByDate", params={'date':full_date})# получить файл на этот день
        schedule = await actual_dates.json()
        new_lessons:List[Lesson] = list()
        for group in schedule["groups"]: # для каждой группы
            for lesson in group["lessons"]: # каждый урок
                new_lessons.append(Lesson(lesson=lesson, group= group.get("name")))# для этой группы
        return new_lessons #список уроков на этот день
    
    async def __get_new_Days(self, session: aiohttp.ClientSession)->List[Day]:#возвращает список дней на которые есть расписание 
        actual_dates = await session.get("https://api.codescript.site/file/getActualDates")
        schedule = await actual_dates.json()
        new_days:List[Day] = list()
        for day in schedule["actual_dates"]: 
            new_days.append(Day(day["full"]))
        return new_days
    
    async def __refresh_days(self, session):# обновляет записи в поле класса на актуальные
        self.__days = await self.__get_new_Days(session)
    
    async def __get_new_Groups(self, session: aiohttp.ClientSession)->List[Group]:# возвращает список актуальных групп
        actual_dates = await session.get("https://api.codescript.site/general/getGroupNames")
        groups = await actual_dates.json()
        new_groups:List[Group] = list()
        for group in groups["group_names"]: # для каждой группы
            new_groups.append(Group(group))
        return new_groups
    
    async def __refresh_groups(self, session):# обновляет записи в поле класса на актуальные
        self.__groups = await self.__get_new_Groups(session)

if __name__ == "__main__":
    print("hi")
    s = ScheldueGetter.get_instance()
    print(s.get_today())