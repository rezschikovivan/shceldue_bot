import time

t1 = time.time()

from botomorph import Filter, Handler, BaseMsg, Sender, Keyboard, start_bots
from botomorph.vkbottle_component import VKBottleComponent
from botomorph.aiogram_component import AiogramComponent

t2 = time.time()
print(t2-t1)

import tokens

vk_token = tokens.vk_token
tgram_token = tokens.tgram_token

class Echo():

    @Handler(Filter().in_text("name2"))
    async def cab8(cls, message:BaseMsg):
        await message.answer(message, "Вы воспользовались кнопкой!")

class VKEcho(Echo, VKBottleComponent):    
    TOKEN = vk_token
    @Handler(Filter().in_text("Hello"))
    async def cab1(cls, message:BaseMsg):
        await message.answer("Hello")
    @Handler()
    async def cab2(cls, message:BaseMsg):

        user:Sender = await message.send_inline_kboard
        print(user.first_name)
        print("PHOTO:  ", message.photo)
        print("DOCUMENT:  ", message.document)
        print("AUDIO:  ", message.audio)
        print("VOICE:  ", message.voice)
        print("VIDEO:  ", message.video)
        print("TEXT:  ", message.text)
        print("DATE:  ", message.date)


class TGEcho(Echo, AiogramComponent):
    TOKEN = tgram_token

    @Handler(Filter().in_text("hi"))
    async def cab2(cls, message:BaseMsg):
        await message.send_inline_kboard(message, keyboard=Keyboard([ [["name", "adata"], ["name","data"]] ]),text="inline keyboard")
    @Handler(Filter().text("hello"))
    async def cab3(cls, message:BaseMsg):
        await message.answer(message, "Cab №22")

import asyncio
print("works")
asyncio.run(start_bots()) # run all bots
#asyncio.run(AiogramComponent.cretae_polling_tasks()[bot_index_of_definition]) # run concrete bot