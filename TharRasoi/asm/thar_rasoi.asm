.model small
.stack 1000h

.data

; ---------------- MESSAGES ----------------

m1 db 13,10,'       **** Welcome To Our Thar Rasoi ****$'
t1 db 13,10,'       **** Taste of Thar, straight from the rasoi ****$'
t2 db 13,10,13,10,' Thank you for visiting Thar Rasoi!$'

m2 db 13,10,13,10,'Enter your choice: $'

m3 db 13,10,'  1. Breakfast Menu$'
m4 db 13,10,'  2. Lunch Menu$'
m5 db 13,10,'  3. Dinner Menu$'

m8 db 13,10,13,10,'*** Choose your food from the menu ***$'
m57 db 13,10,13,10,'Enter your order (1-9): $'
m58 db 13,10,'Quantity (1-99): $'
m59 db 13,10,'Total price: $'

m60 db 13,10,13,10,'1. Go back to main menu$'
m61 db 13,10,'2. Exit$'

m55 db 13,10,13,10,'*** Invalid Entry! ***$'
m56 db 13,10,'Please try again.$'

currency db ' /-$'

; ---------------- BREAKFAST MENU ----------------

b1 db 13,10,'1. Aloo Paratha             60/-$'
b2 db 13,10,'2. Lachha Paratha           50/-$'
b3 db 13,10,'3. Paneer Paratha           80/-$'
b4 db 13,10,'4. Vegetable Sandwich       50/-$'
b5 db 13,10,'5. Moong Dal Chilla         50/-$'
b6 db 13,10,'6. Halwa Puri               60/-$'
b7 db 13,10,'7. Lassi                    50/-$'
b8 db 13,10,'8. Chai                     50/-$'
b9 db 13,10,'9. Coffee                   60/-$'

; ---------------- LUNCH MENU ----------------

l1 db 13,10,'1. Roti                     20/-$'
l2 db 13,10,'2. Naan                     30/-$'
l3 db 13,10,'3. Bajra Roti               40/-$'
l4 db 13,10,'4. Singhre Sabzi            40/-$'
l5 db 13,10,'5. Chibher Sabzi            30/-$'
l6 db 13,10,'6. Mix Sabzi                40/-$'
l7 db 13,10,'7. Dal                      40/-$'
l8 db 13,10,'8. Plain Rice               30/-$'
l9 db 13,10,'9. Raita                    30/-$'

; ---------------- DINNER MENU ----------------

d1 db 13,10,'1. Roti                     20/-$'
d2 db 13,10,'2. Naan                     30/-$'
d3 db 13,10,'3. Aloo Sabzi               50/-$'
d4 db 13,10,'4. Bhindi Fry               40/-$'
d5 db 13,10,'5. Kofta Sabzi              50/-$'
d6 db 13,10,'6. Paaper                   20/-$'
d7 db 13,10,'7. Moong Dal Khichdi        60/-$'
d8 db 13,10,'8. Thari Kuri               40/-$'
d9 db 13,10,'9. Raita                    30/-$'

; ---------------- PRICE TABLES ----------------

breakfastPrices db 60,50,80,50,50,60,50,50,60

lunchPrices db 20,30,40,40,30,40,40,30,30

dinnerPrices db 20,30,50,40,50,20,60,40,30

; ---------------- VARIABLES ----------------

category db 0
unitPrice db 0

quantity dw 0
total dw 0

; DOS buffered input: maximum 2 digits
; FIX (Python integration): INT 21h/0Ah counts the terminating CR inside the
; max-length byte, so 2 allowed only ONE digit and quantities 10-99 could never
; be entered. 3 = two digits + CR. This is the only change to the original.

qtyBuffer db 3,0,3 dup(?)

.code

; =================================================
; MAIN PROGRAM
; =================================================

main proc

    mov ax,@data
    mov ds,ax

; ---------------- MAIN MENU ----------------

main_menu:

    lea dx,m1
    call print_string

    lea dx,t1
    call print_string

    lea dx,m3
    call print_string

    lea dx,m4
    call print_string

    lea dx,m5
    call print_string

    lea dx,m2
    call print_string

    mov ah,01h
    int 21h

    cmp al,'1'
    jne check_lunch

    mov category,1
    jmp near ptr breakfast_menu

check_lunch:

    cmp al,'2'
    jne check_dinner

    mov category,2
    jmp near ptr lunch_menu

check_dinner:

    cmp al,'3'
    jne invalid_entry

    mov category,3
    jmp near ptr dinner_menu

; =================================================
; BREAKFAST MENU
; =================================================

breakfast_menu:

    lea dx,m8
    call print_string

    lea dx,b1
    call print_string

    lea dx,b2
    call print_string

    lea dx,b3
    call print_string

    lea dx,b4
    call print_string

    lea dx,b5
    call print_string

    lea dx,b6
    call print_string

    lea dx,b7
    call print_string

    lea dx,b8
    call print_string

    lea dx,b9
    call print_string

    jmp near ptr order_input

; =================================================
; LUNCH MENU
; =================================================

lunch_menu:

    lea dx,m8
    call print_string

    lea dx,l1
    call print_string

    lea dx,l2
    call print_string

    lea dx,l3
    call print_string

    lea dx,l4
    call print_string

    lea dx,l5
    call print_string

    lea dx,l6
    call print_string

    lea dx,l7
    call print_string

    lea dx,l8
    call print_string

    lea dx,l9
    call print_string

    jmp near ptr order_input

; =================================================
; DINNER MENU
; =================================================

dinner_menu:

    lea dx,m8
    call print_string

    lea dx,d1
    call print_string

    lea dx,d2
    call print_string

    lea dx,d3
    call print_string

    lea dx,d4
    call print_string

    lea dx,d5
    call print_string

    lea dx,d6
    call print_string

    lea dx,d7
    call print_string

    lea dx,d8
    call print_string

    lea dx,d9
    call print_string

    jmp near ptr order_input

; =================================================
; GET FOOD ORDER
; =================================================

order_input:

    lea dx,m57
    call print_string

    mov ah,01h
    int 21h

    cmp al,'1'
    jb invalid_entry

    cmp al,'9'
    ja invalid_entry

    sub al,'1'

    xor ah,ah
    mov si,ax

; Select correct price table

    cmp category,1
    jne check_lunch_price

    mov bx,offset breakfastPrices
    jmp near ptr get_price

check_lunch_price:

    cmp category,2
    jne check_dinner_price

    mov bx,offset lunchPrices
    jmp near ptr get_price

check_dinner_price:

    mov bx,offset dinnerPrices

get_price:

    mov al,[bx+si]

    mov unitPrice,al

; =================================================
; GET QUANTITY (1-99)
; =================================================

ask_quantity:

    lea dx,m58
    call print_string

    mov dx,offset qtyBuffer
    mov ah,0Ah
    int 21h

    mov cl,[qtyBuffer+1]

    cmp cl,1
    je one_digit

    cmp cl,2
    jne invalid_quantity

; Two digit quantity

    mov al,[qtyBuffer+2]

    cmp al,'1'
    jb invalid_quantity

    cmp al,'9'
    ja invalid_quantity

    sub al,'0'

    mov bl,10
    mul bl

    mov bx,ax

    mov al,[qtyBuffer+3]

    cmp al,'0'
    jb invalid_quantity

    cmp al,'9'
    ja invalid_quantity

    sub al,'0'

    xor ah,ah
    add ax,bx

    mov quantity,ax

    jmp near ptr calculate_total

; One digit quantity

one_digit:

    mov al,[qtyBuffer+2]

    cmp al,'1'
    jb invalid_quantity

    cmp al,'9'
    ja invalid_quantity

    sub al,'0'

    xor ah,ah

    mov quantity,ax

; =================================================
; CALCULATE TOTAL
; =================================================

calculate_total:

    mov al,unitPrice
    xor ah,ah

    mov bx,quantity

    mul bx

    mov total,ax

; =================================================
; DISPLAY TOTAL
; =================================================

    lea dx,m59
    call print_string

    mov ax,total
    call print_number

    lea dx,currency
    call print_string

; =================================================
; BACK TO MENU OR EXIT
; =================================================

after_order:

    lea dx,m60
    call print_string

    lea dx,m61
    call print_string

    lea dx,m2
    call print_string

    mov ah,01h
    int 21h

    cmp al,'1'
    jne check_exit

    jmp near ptr main_menu

check_exit:

    cmp al,'2'
    jne invalid_entry

    jmp near ptr program_exit

; =================================================
; INVALID INPUT
; =================================================

invalid_quantity:

    lea dx,m55
    call print_string

    lea dx,m56
    call print_string

    jmp near ptr ask_quantity

invalid_entry:

    lea dx,m55
    call print_string

    lea dx,m56
    call print_string

    jmp near ptr main_menu

; =================================================
; EXIT
; =================================================

program_exit:

    lea dx,t2
    call print_string

    mov ah,4Ch
    int 21h

main endp

; =================================================
; PROCEDURE 1: PRINT STRING
; =================================================

print_string proc near

    mov ah,09h
    int 21h

    ret

print_string endp

; =================================================
; PROCEDURE 2: PRINT NUMBER
; Input: AX = number
; =================================================

print_number proc near

    push bx
    push cx
    push dx

    xor cx,cx

    mov bx,10

convert_digits:

    xor dx,dx

    div bx

    push dx

    inc cx

    cmp ax,0
    jne convert_digits

display_digits:

    pop dx

    add dl,'0'

    mov ah,02h
    int 21h

    loop display_digits

    pop dx
    pop cx
    pop bx

    ret

print_number endp

end main
