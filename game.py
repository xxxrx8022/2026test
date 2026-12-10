mp = 100

def attack(mp): # mp = 100
    return max(0,mp - 20)

def ice(mp):
    return max(0,mp - 10)

def heal(mp):
    return min(100, mp + 30)

# print(attack(mp))
# print(ice(mp))

while True:
    print("현재 체력 : ", mp)
    print("1. 화염공격, 2. 얼음공격, 3. 회복 4. 종료")
    choice = input("선택")

    if choice == "1":
        mp = attack(mp)
    elif choice =="2":
        mp = ice(mp)
    elif choice =="3":
        mp = heal(mp)
    
    if choice == "4":
        break
    else:
        print("다시 입력하세요.")se:
        print("다시 입력하세요.")