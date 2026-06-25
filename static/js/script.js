document.querySelectorAll('.custom-dropdown').forEach(function(dropdown) {
  const toggleBtn = dropdown.querySelector('.dropdown-toggle');
  const menu = dropdown.querySelector('.dropdown-menu');

  toggleBtn.addEventListener('click', function(e) {
    e.stopPropagation();
    // Закроем другие открытые меню
    document.querySelectorAll('.dropdown-menu.show').forEach(function(openMenu) {
      if (openMenu !== menu) {
        openMenu.classList.remove('show');
      }
    });
    // Переключаем отображение текущего меню
    menu.classList.toggle('show');
  });
});

// Закрываем все меню при клике вне
document.addEventListener('click', function() {
  document.querySelectorAll('.dropdown-menu.show').forEach(function(openMenu) {
    openMenu.classList.remove('show');
  });
});

// Получаем элементы
const logoutBtn = document.getElementById('logoutBtn');
const modalOverlay = document.getElementById('logoutModal');
const closeModalBtn = document.getElementById('closeModal');
const cancelBtn = document.getElementById('cancelBtn');

// Открываем модальное окно при клике на кнопку
logoutBtn.addEventListener('click', () => {
  modalOverlay.classList.add('show');
  modalOverlay.setAttribute('aria-hidden', 'false');
});

// Закрываем при клике на крестик или кнопку "Отмена"
closeModalBtn.addEventListener('click', () => {
  closeModal();
});

cancelBtn.addEventListener('click', () => {
  closeModal();
});

// Закрывать при клике вне окна
window.addEventListener('click', (e) => {
  if (e.target === modalOverlay) {
    closeModal();
  }
});

// Функция закрытия
function closeModal() {
  modalOverlay.classList.remove('show');
  modalOverlay.setAttribute('aria-hidden', 'true');
}

// Скрипт для управления переключениями блоков доставки
document.addEventListener('DOMContentLoaded', () => {
    const pickupRadio = document.getElementById('method-pickup');
    const courierRadio = document.getElementById('method-courier');
    
    const pickupBlock = document.getElementById('pickup-block');
    const addressBlock = document.getElementById('address-block');
    
    const cityInput = document.getElementById('city');
    const streetInput = document.getElementById('street');
    const houseInput = document.getElementById('house_number');
    const zipInput = document.getElementById('zip_code');
    const pickupSelect = document.getElementById('pickup_point');

    const labels = {
        city: document.getElementById('label-city'),
        street: document.getElementById('label-street'),
        house: document.getElementById('label-house'),
        zip: document.getElementById('label-zip')
    };

    function toggleDeliveryFields() {
        if (courierRadio.checked) {
            // Включаем курьера, скрываем самовывоз
            addressBlock.style.display = 'block';
            pickupBlock.style.display = 'none';
            
            // Ставим HTML5 валидацию и добавляем визуальные звездочки
            cityInput.required = true; labels.city.classList.add('required');
            streetInput.required = true; labels.street.classList.add('required');
            houseInput.required = true; labels.house.classList.add('required');
            zipInput.required = true; labels.zip.classList.add('required');
            pickupSelect.required = false;
        } else {
            // Включаем самовывоз, скрываем курьера
            addressBlock.style.display = 'none';
            pickupBlock.style.display = 'block';
            
            // Убираем HTML5 валидацию и удаляем звездочки
            cityInput.required = false; labels.city.classList.remove('required');
            streetInput.required = false; labels.street.classList.remove('required');
            houseInput.required = false; labels.house.classList.remove('required');
            zipInput.required = false; labels.zip.classList.remove('required');
            pickupSelect.required = true;
        }
    }

    // Инициализация при первичной загрузке страницы
    toggleDeliveryFields();

    // Назначаем обработчики на радиокнопки
    pickupRadio.addEventListener('change', toggleDeliveryFields);
    courierRadio.addEventListener('change', toggleDeliveryFields);
});