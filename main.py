import math
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import tkinter as tk
from tkinter import messagebox, ttk
from scipy.interpolate import interp1d
from scipy.ndimage import uniform_filter1d

# БАЗА КЛІМАТИЧНИХ ДАНИХ (Кропивницький)
# "sun" - Густина потоку сонячного випромінювання (Вт/м2), температура град.С
CLIMATE_DATA = {
    "Січень": {"sun": 500, "temp": -4.5, "t_min": -7.5, "t_max": 6.5},
    "Лютий": {"sun": 650, "temp": -3.2, "t_min": -6.5, "t_max": 9.1},
    "Березень": {"sun": 750, "temp": 6.5, "t_min": 2.5, "t_max": 14.5},
    "Квітень": {"sun": 850, "temp": 10.2, "t_min": 5.0, "t_max": 20.4},
    "Травень": {"sun": 900, "temp": 16.5, "t_min": 10.5, "t_max": 25.5},
    "Червень": {"sun": 950, "temp": 20.1, "t_min": 14.5, "t_max": 29.7},
    "Липень": {"sun": 980, "temp": 22.4, "t_min": 16.5, "t_max": 34.3},
    "Серпень": {"sun": 920, "temp": 21.6, "t_min": 15.5, "t_max": 29.7},
    "Вересень": {"sun": 850, "temp": 16.8, "t_min": 10.2, "t_max": 25.4},
    "Жовтень": {"sun": 700, "temp": 9.2, "t_min": 5.1, "t_max": 18.3},
    "Листопад": {"sun": 550, "temp": 3.4, "t_min": 0.5, "t_max": 10.3},
    "Грудень": {"sun": 450, "temp": -2.1, "t_min": -5.1, "t_max": 8.9},
}
# d_c - товщина бетону (м2)
# d_p - товщина PCM шару (м2)
# month - місяць
# num_days - кількість днів для симуляції зміни темпеатури

# Головна обчислювальна функція, яка моделює динаміку 
# теплообміну між навколишнім середовищем, стіною Тромба та приміщенням.
def run_physics_engine(d_c, d_p, month, num_days):
# Отримання кліматичних параметрів із бази даних для обраного місяця (за замовчеванням - Березень)
    info = CLIMATE_DATA.get(month, CLIMATE_DATA["Березень"])
    
    # Отримання максимальної потужності потоку енергії (у Вт/м²) сонячного випромінювання
    # що припадає на вертикальну поверхню стіни Тромба в опівдні для обраного періоду.
    max_solar = info["sun"]
    
# Розрахунок загальної тривалості моделювання у хвилинах.
    # Оскільки в одній добі 1440 хвилин (24 години * 60 хвилин), перетворюємо 
    # введену кількість днів у ціле число часових кроків для всього циклу.    
    total_minutes = int(num_days * 1440)
    
# Створення масиву часових міток (осі часу) від 0 до загальної кількості хвилин.
    # np.arange генерує послідовність із кроком 1 хвилина. 
    time = np.arange(0, total_minutes, 1)
    
# Визначення поточної хвилини всередині доби (від 0 до 1399).
    # Операція залишка від ділення (%) дозволяє «зациклити» час: 
    # кожні 1440 хвилин (24 години) відлік починається з нуля.
    # Це необхідно для коректного розрахунку положення сонця та зміни зовнішньої температури.
    time_of_day = time % 1440

# Параметри конструкцій
    # Площа стіни Тромба
    area_wall = 12.0
    
# Розрахунок загальної маси бетонної частини стіни Тромба (у кг).
    # Формула: товщина (м) * густина бетону (2300 кг/м3) * площа поверхні (м2).
    m_c = d_c * 2300.0 * area_wall
    
    # Розрахунок загальної маси шару PCM — парафіну (кг).
    # Формула: товщина шару (м) * густина парафіну (900 кг/м3) * площа стіни (м2).
    m_p = d_p * 900.0 * area_wall
    
    # Питома теплоємність бетону (Дж/(кг·К))
    c_c = 840.0
    
    # Питома теплоємність парафіну (PCM) у твердому та рідкому станах (у Дж/(кг·К))
    c_p_solid, c_p_liquid = 2200.0, 2500.0
    
    # Розрахунок кількості теплоти фазового переходу (теплота плавлення) шаром парафіну (Дж).
    # 230 000 Дж/кг -це питома теплота плавлення парафіну
    lat_heat_total = 230000.0 * m_p
    
    # Температура та Температурний інтервал (плавл/кристаліз) парафіну (град.Цельсія)
    t_melt, dT_melt = 25.0, 1.2
    
# Кімната
    # mass_air: маса повітря в об'ємі кімнати.(об'єм*густина 1.2 кг/м^3)
    mass_air = (4 * 4 * 3) * 1.2
    
    # c_air_effective: теплоємність повітря (з урахуванням меблів)
    #1005.0 — це питома теплоємність повітря (Дж/(кг°C)))
    #Коефіцієнт 100 враховує теплоємність внутрішніх перегородок та меблів (50-150)
    c_air_effective = 1005.0 * 100
    
#  Число 0.12 означає, що на кожен м2 «інших» поверхонь кімната втрачає 0.12 Ватта енергії,
# якщо різниця температур між кімнатою та вулицею становить 1 градус
    u_room_losses = 0.12
# площа всіх поверхонь кімнати, через які йде тепло на вулицю, за винятком самої сонячної стіни.
    area_other_walls = 4 * 4 * 2 + 4 * 3 * 3

# Коефіцієнти тепловіддачі. Вони описують, наскільки інтенсивно поверхня стіни обмінюється теплом
# із повітрям навколо неї. Кількість енергії, яка переходить за 1с через
# 1м2  поверхні при різниці температур в 1 С.
    alpha_out, alpha_in = 11.0, 8.0

# ГЕНЕРАЦІЯ ГЛАДКОГО КЛІМАТУ
#Генератор випадкових чисел вибирає випадкове число в діапазоні від 0.5 до 1.0.
#num_days: Це кількість чисел, які потрібно згенерувати. Один коеф. для кожної доби симуляції.
#daily_sun_scale: Mасив (список), де для кожного дня прописано свій рівень сонячної активності
    daily_sun_scale = np.random.uniform(0.5, 1.0, num_days)
    
#np.repeat(daily_sun_scale, 1440):У нас був масив daily_sun_scale (по одному числу на кожен день
#Наприклад: 0.7, 0.9, 0.6).Функція repeat копіює кожне число 1440 разів (кількість хвилин у добі).
#Результат: Oтримуємо «сходинки» — цілу добу сонце світить на 70%, потім рівно о 00:00 воно миттєво
#стрибає до 90%. Це фізично неможливо.
#uniform_filter1d(..., size=360, mode='nearest'):Це фільтр ковзного середнього.
#Він бере вікно шириною 360 хвилин (6 годин) і «проїжджає» ним по наших «сходинках».    
    sun_scale_minutely = uniform_filter1d(np.repeat(daily_sun_scale, 1440), size=360, mode='nearest')

#Визначення кількості опорних точок для створення випадкових коливань хмарності протягом усієї симуляції.
    num_points = max(2, total_minutes // 180)
    
#створення випадкових коливань погоди. одна нова «випадковість» генерується приблизно кожні 3 години ігрового часу  
    low_freq_points = np.random.uniform(0.85, 1.0, num_points + 1)
#створення рівномірної часової сітки для точок випадкових коливань    
    x_points = np.linspace(0, total_minutes, len(low_freq_points))
#створення математичної функції, яка плавно з’єднує випадкові точки.    
    f_interp = interp1d(x_points, low_freq_points, kind='cubic')
#фінальний коефіцієнт «якості» погоди для кожної хвилини моделюванн    
    smooth_factor = sun_scale_minutely * f_interp(time)

#математичне моделювання світлового дня/ Вдень - дуга, а вночі — пряма лінія на рівні 0
    solar = np.maximum(0, np.sin((time_of_day - 420) * np.pi / 660)) * max_solar * smooth_factor

#встановлює час добового максимуму температури повітря на вулиці
    t_max_time = 420 + 330

#обчислення середньодобової температури повітря для обраного місяця
    t_mean = (info["t_min"] + info["t_max"]) / 2
#відхилення температур від середнього значення протягом доби
    amplitude = (info["t_max"] - info["t_min"]) / 2
#створення ідеальної синусоїди (через функцію косинуса), яка імітує природне добове охолодження та нагрівання повітря.    
    base_temp_out = t_mean + amplitude * np.cos((2 * np.pi / 1440) * (time - t_max_time))
#зміна ідеальної математичної кривої випадковими відхиленнями, що залежать від хмарності
    temp_out_noisy = base_temp_out + (smooth_factor - 0.9) * 3

# Початкові стани
#початковий стан стіни перед початком симуляції (у момент часуt=0)
    temp_wall = [temp_out_noisy[0] + 10]
#початкова температура повітря в кімнаті на початок симуляції    
    temp_room = [temp_out_noisy[0] + 12]
#лічильник поглинутої теплоти парафіном. Значення 0.0 - на початку  PCM повністю у твердому стані    
    current_lat_heat = 0.0
#запуск щохвилинного циклу обчилення параметрів стіни та кімнати (від 1-ї хвилини до кінця масиву time)
    for i in range(1, len(time)):
#поточне значення вуличної температури для конкретного моменту часу.
        curr_t_out = temp_out_noisy[i]
#поточна температура стіни, яка була розрахована на попередньому кроці        
        curr_tw = temp_wall[-1]
#поточна температура повітря всередині приміщення.
        curr_tr = temp_room[-1]
#кількість сонячної енергії яка фактично потрапляє всередину стіни.        
        q_sun = (solar[i] * 0.82 * 0.92) * area_wall
#втрати тепла зі стіни назад на вулицю через скління        
        q_loss_out = alpha_out * (curr_tw - curr_t_out) * area_wall
#кількість теплоти, яка надходить від кімнати до стіни        
        q_to_room = alpha_in * (curr_tw - curr_tr) * area_wall
#накопичена енергія стіною. перехід від потужності до енергії (Дж).(q_sun, q_loss_out, q_to_room) розраховані у Вт. 1 Вт=1 Дж/с)        
        q_net_wall = (q_sun - q_loss_out - q_to_room) * 60
#визначення, чи перебуває РСМ в стані плавлення саме в цю хвилину (True or False)        
        is_melting = (t_melt - dT_melt/2) <= curr_tw <= (t_melt + dT_melt/2)
#визначення, чи може PCM вбирати (абсорбувати) енергію для плавлення.(True or False)
        can_abs = (q_net_wall > 0 and current_lat_heat < lat_heat_total)
#визначення, чи може PCM зараз віддавати накопичену енергію        
        can_rel = (q_net_wall < 0 and current_lat_heat > 0)

#прийняття рішення, чи зараз змінювати температуру стіни, чи її агрегатний стан.
        if is_melting and (can_abs or can_rel):
#попередній рівень енергії в PCM і додає до нього те, що прийшло за останню хвилину (q_net_wall).
            current_lat_heat += q_net_wall
#поточна накопична енергія має бути в межах від 0 до max можливої накопиченої енергії при плавленні           
            current_lat_heat = max(0, min(current_lat_heat, lat_heat_total))
# Температура стіни не змінюється, поки йде плавлення/замерзання
            tw_step = 0
        else:
#динамічний вибір теплоємності залежно від стану матеріалу
            c_eff = c_p_liquid if curr_tw > t_melt else c_p_solid
#розрахунок зміни температури стіни за 1 хвилину        
            tw_step = q_net_wall / (m_p * c_eff + m_c * c_c)
#фіксація результату розрахунку для поточної хвилини
        temp_wall.append(curr_tw + tw_step)
#втрати тепла кімнатою через вікна, двері, стіни, стелю, окрім самої стіни Тромба        
        q_room_loss = u_room_losses * (curr_tr - curr_t_out) * area_other_walls
#передана енергія повітрю іншим тілам всередині кімнати за одну хвилину
        q_net_room = (q_to_room - q_room_loss) * 60
#оновлення температури повітря в кімнаті
        temp_room.append(curr_tr + q_net_room / (mass_air * c_air_effective))

    return time, temp_wall, temp_room, solar, temp_out_noisy

def update_plot():
    try:
        d_c = float(entry_c.get())
        d_p = float(entry_p.get())
        month = month_var.get()
        num_days = int(days_var.get())
        
        time, temps_w, temps_r, solar, temp_out = run_physics_engine(d_c / 100.0, d_p / 100.0, month, num_days)
       
        for widget in plot_frame.winfo_children(): widget.destroy()
        
        fig, ax1 = plt.subplots(figsize=(7.5, 5), dpi=100)
        
       
        ax1.plot(time/60, temps_w, color='#1f77b4', lw=2, label='Температура стіни (°C)') 
        ax1.plot(time/60, temps_r, color='#2ecc71', lw=2, label='Температура в кімнаті (°C)')
        ax1.fill_between(time/60, 18, 24, color='#2ecc71', alpha=0.15, label='Зона комфорту (18-24°C)')
        ax1.axhline(y=25, color='#e74c3c', ls='--', alpha=0.5, label='Точка плавлення PCM (25°C)')
        ax1.plot(time/60, temp_out, color='cyan', lw=1.5, alpha=0.7, label='Температура на вулиці (°C)')

        ax2 = ax1.twinx()
        ax2.plot(time/60, solar, color='#f39c12', lw=1, ls='--', alpha=0.4, label='Густина потоку сонячного випромінювання, (Вт/м²)')
        ax2.set_ylabel("Густина потоку сонячного випромінювання, (Вт/м²)", color='#f39c12')
        ax2.tick_params(axis='y', labelcolor='#f39c12')
        
        # --- НАЛАШТУВАННЯ ОСІ X (ПО МЕЖАХ ДІБ) ---
        days_count = int(days_var.get())
        

        tick_positions = [24 * i for i in range(days_count + 1)]
        

        tick_labels = [f"{i} доба" if i > 0 else "0" for i in range(days_count + 1)]
        
        ax1.set_xticks(tick_positions)
        ax1.set_xticklabels(tick_labels)
        

        ax1.grid(True, which='major', axis='x', color='gray', linestyle='--', alpha=0.8)
        
        ax1.set_xlabel("Час моделювання (доби)")
        
      
        
        ax1.set_title(f"Моделювання: {month} ({num_days} доби)", fontsize=12, fontweight='bold')
        ax1.set_xlabel("Час (години)")
        ax1.set_ylabel("Температура (°C)")
        ax1.grid(True, linestyle=':', alpha=0.6)
        
        lines1, labels1 = ax1.get_legend_handles_labels()
        lines2, labels2 = ax2.get_legend_handles_labels()
        ax1.legend(lines1 + lines2, labels1 + labels2, loc='lower right', fontsize=8)
        
        canvas = FigureCanvasTkAgg(fig, master=plot_frame)
        canvas.draw()
        canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
        
    except Exception as e:
        messagebox.showerror("Помилка", f"Введіть числові значення! ({e})")

#GUI
root = tk.Tk()
root.title("Моделювання багатоденної теплової інерції у стіні Тромба з PCM")
root.geometry("1100x900")
root.state('zoomed')
root.configure(bg="#ecf0f1")

def on_closing():
    plt.close('all')
    root.quit()
    root.destroy()

root.protocol("WM_DELETE_WINDOW", on_closing)

header = tk.Frame(root, bg="#2c3e50", pady=15)
header.pack(fill=tk.X)
tk.Label(header, text="Моделювання багатоденної теплової інерції у стіні Тромба з PCM", 
         font=("Segoe UI", 16, "bold"), bg="#2c3e50", fg="white").pack()

ctrl = tk.LabelFrame(root, text=" Параметри симуляції ", font=("Arial", 10, "bold"), 
                      pady=15, padx=20, bg="#ecf0f1", relief=tk.GROOVE)
ctrl.pack(pady=10, padx=20, fill=tk.X)

tk.Label(ctrl, text="Місяць:", bg="#ecf0f1").grid(row=0, column=0, sticky='w')
month_var = tk.StringVar(value="Березень")
ttk.Combobox(ctrl, textvariable=month_var, values=list(CLIMATE_DATA.keys()), width=12).grid(row=0, column=1, padx=5, sticky='w')

tk.Label(ctrl, text="Діб:", bg="#ecf0f1").grid(row=0, column=2, sticky='w')
days_var = tk.StringVar(value="2")
ttk.Combobox(ctrl, textvariable=days_var, values=["1", "2", "3", "5", "7", "14", "21", "30"], width=5).grid(row=0, column=3, padx=5, sticky='w')

thickness_frame = tk.Frame(ctrl, bg="#ecf0f1")
thickness_frame.grid(row=1, column=0, columnspan=3, pady=15, sticky='w')

tk.Label(thickness_frame, text="Бетон (см):", bg="#ecf0f1").pack(side=tk.LEFT)
entry_c = tk.Entry(thickness_frame, width=6)
entry_c.insert(0, "40")
entry_c.pack(side=tk.LEFT, padx=5)

tk.Label(thickness_frame, text="PCM (см):", bg="#ecf0f1").pack(side=tk.LEFT, padx=(15, 0))
entry_p = tk.Entry(thickness_frame, width=6)
entry_p.insert(0, "2.5")
entry_p.pack(side=tk.LEFT, padx=5)

btn = tk.Button(ctrl, text="ЗАПУСТИТИ АНАЛІЗ", command=update_plot, bg="#27ae60", fg="white", 
                font=("Arial", 11, "bold"), padx=20, pady=5)
btn.grid(row=1, column=3, sticky='w', padx=25)

plot_frame = tk.Frame(root, bg="white", bd=2, relief=tk.SUNKEN)
plot_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)

root.after(500, update_plot)
root.mainloop()