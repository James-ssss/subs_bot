from aiogram.fsm.state import State, StatesGroup


class Profile(StatesGroup):
    contacts = State()


class AdCreate(StatesGroup):
    text = State()


class Promo(StatesGroup):
    code = State()


class Reject(StatesGroup):
    reason = State()


class ModBalance(StatesGroup):
    tg_id = State()
    amount = State()


class ModContacts(StatesGroup):
    tg_id = State()
    contacts = State()
    
class ModDeleteUser(StatesGroup):
    tg_id = State()
    confirm = State()

class LeaveReview(StatesGroup):
    comment = State()
