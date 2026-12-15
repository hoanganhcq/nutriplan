/**
 * Dữ liệu đề xuất thực đơn 3 ngày với món ăn Việt quen thuộc,
 * kèm giải thích đơn giản, mẹo nấu và danh sách đi chợ theo từng ngày.
 */

export const DIET_MODES = [
  {
    id: 'low-salt',
    label: 'Ăn nhạt, nhẹ muối',
    shortDesc: 'Ưu tiên món hấp, luộc, canh rau và giảm tối đa món kho mặn hay nước chấm đậm.',
  },
  {
    id: 'low-sugar',
    label: 'Giảm đường, vừa cơm',
    shortDesc: 'Tăng rau xanh ăn trước bữa, giảm tinh bột trắng và tránh các món nêm đường nhiều.',
  },
  {
    id: 'soft-food',
    label: 'Món mềm, dễ nhai',
    shortDesc: 'Chọn cháo, súp, đậu phụ, cá hấp và rau nấu chín mềm để người lớn tuổi dễ ăn, dễ tiêu.',
  },
  {
    id: 'balanced',
    label: 'Cân đối cho cả nhà',
    shortDesc: 'Mâm cơm Việt hài hòa đạm, rau và tinh bột, dễ nấu chung cho cả ông bà và con cháu.',
  },
];

const MENU_BY_MODE = {
  'low-salt': {
    days: [
      {
        day: 1,
        title: 'Ngày 1',
        theme: 'Thanh đạm, nhẹ muối',
        meals: {
          breakfast: [
            {
              id: 'ls-d1-b1',
              title: 'Cháo thịt bằm cà rốt nấu nhạt',
              dishes: ['Cháo gạo tẻ nấu thịt nạc bằm (1 bát vừa)', 'Cà rốt cắt hạt lựu nấu mềm', '1 quả chuối chín nhỏ'],
              nutrition: { kcal: 340, carb: 46, protein: 18, fiber: 4.5, sodium: 290 },
              why: 'Cháo ấm bụng, dễ tiêu vào buổi sáng và chỉ cần nêm rất ít gia vị vì vị ngọt tự nhiên từ thịt và cà rốt đã đủ ngon.',
              cookTip: 'Nêm hành lá, gừng sợi và tiêu nhẹ thay cho bột ngọt hay nước mắm.',
              groceries: ['Thịt nạc bằm (100 g)', 'Cà rốt (1 củ nhỏ)', 'Chuối chín (2 quả)'],
            },
            {
              id: 'ls-d1-b2',
              title: 'Bún mọc nấu dọc mùng ít muối',
              dishes: ['Bún tươi (1 bát nhỏ)', 'Mọc thịt nấm hương (4 viên)', 'Dọc mùng, rau thơm'],
              nutrition: { kcal: 365, carb: 48, protein: 19, fiber: 3.8, sodium: 360 },
              why: 'Nước dùng ninh từ nấm hương và củ cải giúp bát bún ngọt thanh mà không cần nêm nhiều muối.',
              cookTip: 'Không cần chấm thêm nước mắm mặn, vắt chút chanh tươi sẽ dậy vị hơn.',
              groceries: ['Bún tươi (200 g)', 'Giò sống + nấm hương', 'Dọc mùng, hành ngò'],
            },
          ],
          lunch: [
            {
              id: 'ls-d1-l1',
              title: 'Cá diêu hồng hấp gừng và canh rau ngót',
              dishes: ['Cá diêu hồng hấp gừng hành (1 khứa vừa)', 'Canh rau ngót nấu thịt nạc (1 bát)', 'Cơm trắng (1 bát lưng)'],
              nutrition: { kcal: 510, carb: 54, protein: 34, fiber: 6.2, sodium: 410 },
              why: 'Cá hấp giữ nguyên chất đạm tốt cho tim mạch mà lượng muối chỉ bằng một phần ba so với cá kho tộ.',
              cookTip: 'Lót sả và gừng dưới đáy đĩa khi hấp giúp cá thơm ngọt, không bị tanh.',
              groceries: ['Cá diêu hồng (1 khứa 200 g)', 'Rau ngót (1 bó)', 'Gừng tươi, hành lá'],
            },
            {
              id: 'ls-d1-l2',
              title: 'Thịt gà ta luộc và canh bí đao nấu tôm',
              dishes: ['Thịt ức gà luộc bỏ da (100 g)', 'Canh bí đao nấu tôm tươi (1 bát)', 'Cơm trắng (1 bát lưng)'],
              nutrition: { kcal: 495, carb: 52, protein: 36, fiber: 5.4, sodium: 390 },
              why: 'Gà bỏ da ít mỡ bão hòa, kết hợp canh bí đao mát lành giúp giảm cảm giác khô miệng khi ăn nhạt.',
              cookTip: 'Thay muối tiêu bằng muối chấm pha loãng kèm nhiều nước cốt chanh và lá chanh.',
              groceries: ['Ức gà ta (200 g)', 'Bí đao (300 g)', 'Tôm tươi (100 g)'],
            },
          ],
          dinner: [
            {
              id: 'ls-d1-d1',
              title: 'Đậu phụ sốt cà chua và rau cải luộc',
              dishes: ['Đậu phụ non sốt cà chua tươi (1 đĩa nhỏ)', 'Rau cải ngọt luộc (1 đĩa vừa)', 'Cơm trắng (nửa bát lưng)'],
              nutrition: { kcal: 410, carb: 44, protein: 20, fiber: 7.4, sodium: 350 },
              why: 'Bữa tối nhẹ bụng, nhiều kali từ rau cải và cà chua giúp cơ thể đào thải bớt lượng natri dư thừa.',
              cookTip: 'Dùng cà chua chín đỏ hầm nhuyễn để tạo vị chua ngọt tự nhiên, hạn chế nêm xì dầu.',
              groceries: ['Đậu phụ non (2 bìa)', 'Cà chua chín (3 quả)', 'Rau cải ngọt (1 bó)'],
            },
            {
              id: 'ls-d1-d2',
              title: 'Trứng hấp nấm hương và canh mồng tơi',
              dishes: ['Trứng gà hấp nấm hương thịt bằm (1 chén)', 'Canh mồng tơi nấu cua hoặc tôm (1 bát)', 'Cơm trắng (nửa bát lưng)'],
              nutrition: { kcal: 425, carb: 42, protein: 22, fiber: 5.8, sodium: 370 },
              why: 'Món hấp mềm dễ ăn vào buổi tối, không dùng dầu chiên nên không gây đầy bụng trước khi ngủ.',
              cookTip: 'Đánh trứng với chút nước ấm theo tỉ lệ 1:1 để thành phẩm mịn và không bị mặn.',
              groceries: ['Trứng gà (2 quả)', 'Nấm hương khô', 'Rau mồng tơi (1 bó)'],
            },
          ],
        },
      },
      {
        day: 2,
        title: 'Ngày 2',
        theme: 'Đủ đạm, tốt tim mạch',
        meals: {
          breakfast: [
            {
              id: 'ls-d2-b1',
              title: 'Yến mạch nấu sữa tươi không đường',
              dishes: ['Cháo yến mạch cán dẹt (1 bát vừa)', 'Sữa tươi không đường (180 ml)', 'Táo cắt miếng nhỏ'],
              nutrition: { kcal: 330, carb: 44, protein: 14, fiber: 6.5, sodium: 160 },
              why: 'Yến mạch giàu chất xơ hòa tan rất tốt cho mạch máu và gần như không chứa muối.',
              cookTip: 'Nấu yến mạch mềm kỹ khoảng 5 phút rồi mới cho táo vào để dễ nhai.',
              groceries: ['Yến mạch cán dẹt', 'Sữa tươi không đường (1 hộp)', 'Táo tươi (1 quả)'],
            },
            {
              id: 'ls-d2-b2',
              title: 'Khoai lang luộc và trứng gà luộc',
              dishes: ['Khoai lang mật luộc (1 củ vừa)', 'Trứng gà luộc chín tới (1 quả)', 'Sữa đậu nành ít đường (1 ly nhỏ)'],
              nutrition: { kcal: 355, carb: 48, protein: 15, fiber: 5.2, sodium: 185 },
              why: 'Bữa sáng gọn nhẹ, không qua chiên xào và giữ trọn vị ngọt bùi tự nhiên của khoai lang.',
              cookTip: 'Chọn khoai củ nhỏ, hấp cách thủy để khoai dẻo ngọt mà không bị nhạt nước.',
              groceries: ['Khoai lang (2 củ vừa)', 'Trứng gà (2 quả)', 'Sữa đậu nành không đường'],
            },
          ],
          lunch: [
            {
              id: 'ls-d2-l1',
              title: 'Tôm rim nhạt lá chanh và canh cải cúc',
              dishes: ['Tôm sú rim nhạt không đường (100 g)', 'Canh cải cúc nấu thịt nạc (1 bát)', 'Cơm trắng (1 bát lưng)'],
              nutrition: { kcal: 485, carb: 52, protein: 32, fiber: 5.6, sodium: 430 },
              why: 'Tôm cung cấp canxi và đạm dễ hấp thu, ăn kèm canh cải cúc dịu nhẹ giúp cân bằng vị giác.',
              cookTip: 'Rim tôm với tỏi phi thơm và rắc lá chanh thái chỉ thay vì kho mặn.',
              groceries: ['Tôm sú tươi (200 g)', 'Rau cải cúc (1 bó)', 'Lá chanh tươi'],
            },
            {
              id: 'ls-d2-l2',
              title: 'Cá hồi áp chảo ít dầu và súp lơ luộc',
              dishes: ['Cá hồi áp chảo (1 miếng 110 g)', 'Súp lơ xanh, cà rốt luộc (1 đĩa)', 'Cơm trắng (1 bát lưng)'],
              nutrition: { kcal: 530, carb: 50, protein: 31, fiber: 6.4, sodium: 320 },
              why: 'Cá hồi giàu chất béo tốt omega-3 hỗ trợ tim mạch, chỉ cần áp chảo không cần ướp mặn.',
              cookTip: 'Áp chảo bằng chảo chống dính với lửa vừa, rắc chút thì là hoặc vắt chanh khi ăn.',
              groceries: ['Cá hồi phi lê (150 g)', 'Súp lơ xanh (1 bông nhỏ)', 'Cà rốt (1 củ)'],
            },
          ],
          dinner: [
            {
              id: 'ls-d2-d1',
              title: 'Canh chua cá lóc nấu nhạt và rau luộc',
              dishes: ['Canh chua cá lóc dọc mùng giá đỗ (1 bát lớn)', 'Bầu luộc chấm vừng lạc nhạt (1 đĩa nhỏ)', 'Cơm trắng (nửa bát lưng)'],
              nutrition: { kcal: 435, carb: 46, protein: 26, fiber: 6.1, sodium: 390 },
              why: 'Vị chua nhẹ từ me và cà chua giúp bữa cơm ngon miệng dù giảm hẳn lượng nước mắm.',
              cookTip: 'Nêm nước cốt me và dứa chín vừa đủ để nước canh thanh, tránh nêm đường nhiều.',
              groceries: ['Cá lóc cắt khúc (200 g)', 'Giá đỗ, đậu bắp, cà chua', 'Bầu non (1/2 quả)'],
            },
            {
              id: 'ls-d2-d2',
              title: 'Thịt nạc vai hấp nấm và canh rau dền',
              dishes: ['Thịt nạc vai thái mỏng hấp nấm rơm (100 g)', 'Canh rau dền nấu tôm khô (1 bát)', 'Cơm trắng (nửa bát lưng)'],
              nutrition: { kcal: 440, carb: 43, protein: 27, fiber: 5.5, sodium: 365 },
              why: 'Thịt hấp mềm, ít mỡ và kết hợp rau dền giàu sắt giúp bữa tối nhẹ nhàng, dễ ngủ.',
              cookTip: 'Rửa sạch tôm khô và ngâm nước ấm trước khi nấu để giảm lượng muối bám sẵn.',
              groceries: ['Thịt nạc vai (150 g)', 'Nấm rơm (100 g)', 'Rau dền đỏ (1 bó)'],
            },
          ],
        },
      },
      {
        day: 3,
        title: 'Ngày 3',
        theme: 'Đổi vị, nhiều rau xanh',
        meals: {
          breakfast: [
            {
              id: 'ls-d3-b1',
              title: 'Phở gà ta nước trong ít muối',
              dishes: ['Bánh phở tươi (1 bát nhỏ)', 'Thịt gà xé bỏ da (80 g)', 'Hành lá, giá trụng chín'],
              nutrition: { kcal: 375, carb: 49, protein: 22, fiber: 3.2, sodium: 420 },
              why: 'Đổi vị cuối tuần với món nước quen thuộc nhưng giảm bớt nước dùng và tăng rau giá trụng.',
              cookTip: 'Nên ăn chủ yếu cái và húp khoảng nửa bát nước dùng để giữ lượng muối ở mức thấp.',
              groceries: ['Bánh phở tươi (200 g)', 'Ức gà ta (150 g)', 'Giá đỗ, hành ngò'],
            },
            {
              id: 'ls-d3-b2',
              title: 'Cháo đậu xanh bí đỏ hạt sen',
              dishes: ['Cháo đậu xanh bí đỏ (1 bát lớn)', 'Hạt sen tươi ninh nhừ', '1 hộp sữa chua không đường'],
              nutrition: { kcal: 345, carb: 52, protein: 13, fiber: 6.8, sodium: 120 },
              why: 'Bí đỏ và hạt sen vừa dễ ăn, vừa hỗ trợ giấc ngủ và gần như không chứa natri.',
              cookTip: 'Ninh hạt sen trước 15 phút cho bở mềm rồi mới cho gạo và bí đỏ vào.',
              groceries: ['Bí đỏ (200 g)', 'Đậu xanh cà vỏ, hạt sen', 'Sữa chua không đường'],
            },
          ],
          lunch: [
            {
              id: 'ls-d3-l1',
              title: 'Cá basa hấp bầu và rau muống luộc',
              dishes: ['Cá basa phi lê hấp cùng bầu non (120 g)', 'Rau muống luộc nước sấu (1 đĩa vừa)', 'Cơm trắng (1 bát lưng)'],
              nutrition: { kcal: 500, carb: 53, protein: 30, fiber: 6.6, sodium: 360 },
              why: 'Cá basa mềm, ít xương dăm rất an toàn cho người lớn tuổi, hấp cùng bầu giúp cá ngọt tự nhiên.',
              cookTip: 'Thả 2 quả sấu hoặc vắt chanh vào nước luộc rau để có bát canh chua nhẹ giải nhiệt.',
              groceries: ['Cá basa phi lê (200 g)', 'Bầu non (1/2 quả)', 'Rau muống (1 bó)'],
            },
            {
              id: 'ls-d3-l2',
              title: 'Đậu phụ nhồi thịt hấp và canh su hào',
              dishes: ['Đậu phụ nhồi thịt nạc hấp nấm (2 miếng)', 'Canh su hào cà rốt nấu xương bỏ mỡ (1 bát)', 'Cơm trắng (1 bát lưng)'],
              nutrition: { kcal: 515, carb: 54, protein: 29, fiber: 5.9, sodium: 410 },
              why: 'Kết hợp đạm thực vật và động vật hài hòa, không cần rán đậu trước nên giảm hẳn dầu mỡ.',
              cookTip: 'Trộn nấm mèo băm nhỏ vào nhân thịt để miếng đậu mềm thơm mà không cần nêm mặn.',
              groceries: ['Đậu phụ trắng (3 bìa)', 'Thịt nạc bằm (120 g)', 'Su hào, cà rốt'],
            },
          ],
          dinner: [
            {
              id: 'ls-d3-d1',
              title: 'Canh bí đỏ đậu phộng và cải thìa xào tỏi',
              dishes: ['Canh bí đỏ nấu đậu phộng mềm (1 bát)', 'Cải thìa xào tỏi ít dầu (1 đĩa)', 'Ức gà áp chảo nhạt (80 g)', 'Cơm trắng (nửa bát lưng)'],
              nutrition: { kcal: 445, carb: 46, protein: 25, fiber: 7.2, sodium: 330 },
              why: 'Bữa tối đầy đủ rau củ nhiều màu sắc, giàu chất xơ giúp no lâu mà không nặng bụng.',
              cookTip: 'Chần sơ cải thìa qua nước sôi trước khi xào nhanh với 1 thìa nhỏ dầu ăn để rau xanh giòn.',
              groceries: ['Bí đỏ (200 g)', 'Cải thìa (1 bó)', 'Ức gà (120 g)'],
            },
            {
              id: 'ls-d3-d2',
              title: 'Súp gà nấm ngô non và salad dưa leo',
              dishes: ['Súp gà xé nấm hương ngô non (1 bát lớn)', 'Dưa leo, cà chua bi trộn dầu ô liu (1 đĩa nhỏ)'],
              nutrition: { kcal: 390, carb: 38, protein: 24, fiber: 5.4, sodium: 350 },
              why: 'Súp nóng dễ ăn, lượng tinh bột vừa phải vào buổi tối và bổ sung thêm rau tươi giòn mát.',
              cookTip: 'Dùng bột năng pha loãng tạo độ sánh nhẹ, hạn chế hạt nêm công nghiệp.',
              groceries: ['Thịt gà xé (120 g)', 'Ngô ngọt, nấm hương', 'Dưa leo, cà chua bi'],
            },
          ],
        },
      },
    ],
  },
  'low-sugar': {
    days: [
      {
        day: 1,
        title: 'Ngày 1',
        theme: 'Ổn định đường huyết',
        meals: {
          breakfast: [
            {
              id: 'lg-d1-b1',
              title: 'Trứng ốp ít dầu, bánh mì nguyên cám và rau',
              dishes: ['Bánh mì nguyên cám (1 lát vừa)', 'Trứng gà ốp ít dầu (1 quả)', 'Dưa leo, cà chua tươi'],
              nutrition: { kcal: 310, carb: 28, protein: 16, fiber: 5.6, sodium: 310 },
              why: 'Bánh mì nguyên cám tiêu hóa chậm hơn bánh mì trắng, kết hợp trứng và rau giúp đường huyết tăng từ từ.',
              cookTip: 'Nên ăn rau và trứng trước rồi mới ăn bánh mì để ổn định đường sau ăn tốt hơn.',
              groceries: ['Bánh mì nguyên cám', 'Trứng gà (2 quả)', 'Dưa leo, cà chua'],
            },
            {
              id: 'lg-d1-b2',
              title: 'Sữa chua không đường, hạt chia và ổi',
              dishes: ['Sữa chua không đường (1 hộp)', 'Hạt chia ngâm nở (1 thìa cà phê)', 'Ổi bỏ hạt (1/2 quả vừa)'],
              nutrition: { kcal: 265, carb: 26, protein: 11, fiber: 6.4, sodium: 110 },
              why: 'Ổi ít đường nhưng rất giàu chất xơ và vitamin C, ăn cùng sữa chua không đường giúp no nhẹ buổi sáng.',
              cookTip: 'Ngâm hạt chia với nước ấm 10 phút trước khi trộn để dễ nuốt và dễ tiêu.',
              groceries: ['Sữa chua không đường', 'Hạt chia', 'Ổi tươi (1 quả)'],
            },
          ],
          lunch: [
            {
              id: 'lg-d1-l1',
              title: 'Cá thu hấp xì dầu nhạt và cơm gạo lứt',
              dishes: ['Cá thu hấp gừng hành (1 khứa 120 g)', 'Rau cải xanh luộc (1 đĩa lớn)', 'Cơm gạo lứt trộn gạo trắng (nửa bát)'],
              nutrition: { kcal: 465, carb: 36, protein: 34, fiber: 7.5, sodium: 390 },
              why: 'Giảm một nửa lượng cơm trắng và tăng gấp đôi đĩa rau luộc giúp giảm rõ rệt lượng tinh bột hấp thu nhanh.',
              cookTip: 'Ngâm gạo lứt 2 tiếng trước khi nấu chung với gạo trắng để cơm dẻo mềm, ông bà dễ ăn.',
              groceries: ['Cá thu cắt khúc (150 g)', 'Rau cải xanh (1 bó)', 'Gạo lứt dẻo'],
            },
            {
              id: 'lg-d1-l2',
              title: 'Ức gà áp chảo và canh khổ qua nhồi thịt',
              dishes: ['Ức gà áp chảo thảo mộc (110 g)', 'Canh khổ qua nhồi thịt nạc (1 bát)', 'Cơm trắng (nửa bát lưng)'],
              nutrition: { kcal: 455, carb: 34, protein: 37, fiber: 6.2, sodium: 410 },
              why: 'Khổ qua giàu chất xơ, kết hợp nguồn đạm nạc từ ức gà giúp no lâu mà không cần ăn nhiều cơm.',
              cookTip: 'Bỏ sạch ruột trắng của khổ qua và chần nước sôi 1 phút để canh bớt đắng, dễ ăn hơn.',
              groceries: ['Ức gà (150 g)', 'Khổ qua (2 quả)', 'Thịt nạc bằm (100 g)'],
            },
          ],
          dinner: [
            {
              id: 'lg-d1-d1',
              title: 'Đậu phụ hấp nấm và canh rau dền tôm',
              dishes: ['Đậu phụ hấp nấm hương hành lá (2 bìa nhỏ)', 'Canh rau dền nấu tôm tươi (1 bát)', 'Cơm gạo lứt trộn (nửa bát nhỏ)'],
              nutrition: { kcal: 390, carb: 32, protein: 24, fiber: 6.8, sodium: 340 },
              why: 'Bữa tối ít tinh bột và không có đường nêm, giúp đường huyết buổi sáng hôm sau ổn định hơn.',
              cookTip: 'Ưu tiên ăn hết phần rau và đậu trước, ăn cơm sau cùng.',
              groceries: ['Đậu phụ non (2 bìa)', 'Rau dền (1 bó)', 'Tôm tươi (100 g)'],
            },
            {
              id: 'lg-d1-d2',
              title: 'Tôm hấp sả và bông cải xanh luộc',
              dishes: ['Tôm sú hấp sả (120 g)', 'Bông cải xanh luộc (1 đĩa vừa)', 'Cơm trắng (nửa bát nhỏ)'],
              nutrition: { kcal: 380, carb: 30, protein: 30, fiber: 5.9, sodium: 310 },
              why: 'Đạm tinh khiết từ tôm không làm tăng đường huyết, bông cải xanh giàu chất xơ giúp no êm bụng.',
              cookTip: 'Hấp tôm vừa chín tới để giữ độ giòn ngọt, không cần chấm nước sốt có đường.',
              groceries: ['Tôm sú (150 g)', 'Bông cải xanh (1 bông)', 'Sả cây'],
            },
          ],
        },
      },
      {
        day: 2,
        title: 'Ngày 2',
        theme: 'Nhiều chất xơ, ít tinh bột nhanh',
        meals: {
          breakfast: [
            {
              id: 'lg-d2-b1',
              title: 'Cháo yến mạch nấu nấm và trứng',
              dishes: ['Yến mạch nguyên hạt nấu mặn (1 bát vừa)', 'Trứng gà đánh tan (1 quả)', 'Nấm hương, hành lá'],
              nutrition: { kcal: 320, carb: 33, protein: 16, fiber: 6.2, sodium: 280 },
              why: 'Yến mạch có chỉ số đường huyết thấp hơn cháo gạo trắng, kết hợp trứng giúp no đều suốt buổi sáng.',
              cookTip: 'Không nấu yến mạch quá nhuyễn thành hồ để giữ cấu trúc chất xơ làm chậm hấp thu đường.',
              groceries: ['Yến mạch cán dẹt', 'Trứng gà (2 quả)', 'Nấm hương tươi'],
            },
            {
              id: 'lg-d2-b2',
              title: 'Bún gạo lứt nấu thịt nạc và rau',
              dishes: ['Bún gạo lứt (1 bát nhỏ)', 'Thịt nạc vai thái mỏng (70 g)', 'Cải thìa trụng chín'],
              nutrition: { kcal: 345, carb: 38, protein: 20, fiber: 5.1, sodium: 360 },
              why: 'Bún gạo lứt giàu chất xơ hơn bún trắng thông thường, ăn kèm nhiều cải thìa giúp đường tăng chậm.',
              cookTip: 'Nêm nước dùng thanh bằng củ cải trắng, không cho đường phèn.',
              groceries: ['Bún gạo lứt khô', 'Thịt nạc vai (100 g)', 'Cải thìa (1 bó)'],
            },
          ],
          lunch: [
            {
              id: 'lg-d2-l1',
              title: 'Cá rô phi nướng giấy bạc và canh mướp',
              dishes: ['Cá rô phi bọc giấy bạc nướng gừng thì là (130 g)', 'Canh mướp hương nấu tôm (1 bát)', 'Cơm gạo lứt trộn (nửa bát)'],
              nutrition: { kcal: 470, carb: 35, protein: 35, fiber: 6.4, sodium: 370 },
              why: 'Món nướng giấy bạc không cần dầu hay nước hàng có đường, giữ vị thơm tự nhiên cho bữa trưa.',
              cookTip: 'Rọc nhẹ thân cá và nhét gừng, thì là vào trong để cá thơm mềm mà không bị khô.',
              groceries: ['Cá rô phi phi lê (200 g)', 'Mướp hương (1 quả)', 'Thì là, gừng'],
            },
            {
              id: 'lg-d2-l2',
              title: 'Thịt bò xào đậu cô ve ít dầu',
              dishes: ['Thịt bò nạc xào đậu cô ve (1 đĩa vừa)', 'Canh bí xanh nấu gừng (1 bát)', 'Cơm trắng (nửa bát lưng)'],
              nutrition: { kcal: 480, carb: 36, protein: 33, fiber: 6.8, sodium: 390 },
              why: 'Đậu cô ve và bí xanh bổ sung chất xơ dồi dào, thịt bò nạc cung cấp sắt và đạm bền vững.',
              cookTip: 'Xào nhanh trên lửa lớn với 1 thìa nhỏ dầu thực vật, không nêm dầu hào nhiều đường.',
              groceries: ['Thịt bò thăn (120 g)', 'Đậu cô ve (200 g)', 'Bí xanh (200 g)'],
            },
          ],
          dinner: [
            {
              id: 'lg-d2-d1',
              title: 'Canh chua tôm giá đỗ và đậu phụ luộc',
              dishes: ['Canh chua tôm nấu giá đỗ, đậu bắp (1 bát lớn)', 'Đậu phụ trắng luộc nóng (2 miếng)', 'Cơm gạo lứt trộn (nửa bát nhỏ)'],
              nutrition: { kcal: 400, carb: 33, protein: 25, fiber: 6.9, sodium: 380 },
              why: 'Đậu bắp chứa nhiều chất nhầy tự nhiên hỗ trợ làm chậm hấp thu đường sau bữa tối.',
              cookTip: 'Nấu canh chua không nêm đường, chỉ dùng vị ngọt tự nhiên của cà chua và tôm tươi.',
              groceries: ['Tôm tươi (120 g)', 'Đậu bắp, giá đỗ, cà chua', 'Đậu phụ trắng (2 bìa)'],
            },
            {
              id: 'lg-d2-d2',
              title: 'Trứng đúc rau củ áp chảo và canh cải',
              dishes: ['Trứng gà đúc bí ngòi cà rốt (1 đĩa nhỏ)', 'Canh cải ngọt nấu gừng (1 bát)', 'Cơm trắng (nửa bát nhỏ)'],
              nutrition: { kcal: 395, carb: 31, protein: 20, fiber: 5.5, sodium: 340 },
              why: 'Tăng rau củ trộn ngay trong món trứng giúp đĩa ăn đầy đặn mà không cần ăn nhiều cơm.',
              cookTip: 'Bào sợi bí ngòi và vắt bớt nước trước khi trộn trứng để món chín đều, ít dính chảo.',
              groceries: ['Trứng gà (2 quả)', 'Bí ngòi (1/2 quả)', 'Rau cải ngọt (1 bó)'],
            },
          ],
        },
      },
      {
        day: 3,
        title: 'Ngày 3',
        theme: 'Nhẹ nhàng, đa dạng món',
        meals: {
          breakfast: [
            {
              id: 'lg-d3-b1',
              title: 'Đậu phụ nóng, trứng luộc và bưởi',
              dishes: ['Đậu phụ luộc nóng (1 bìa vừa)', 'Trứng gà luộc (1 quả)', '3 múi bưởi tươi'],
              nutrition: { kcal: 295, carb: 24, protein: 19, fiber: 4.8, sodium: 150 },
              why: 'Bưởi có lượng đường thấp và giàu chất xơ, kết hợp đạm từ trứng và đậu phụ giúp giữ đường huyết rất êm.',
              cookTip: 'Ăn trực tiếp múi bưởi thay vì ép nước để giữ trọn phần xơ có lợi.',
              groceries: ['Đậu phụ tươi (2 bìa)', 'Trứng gà (2 quả)', 'Bưởi da xanh (1/2 quả)'],
            },
            {
              id: 'lg-d3-b2',
              title: 'Khoai lang luộc nửa củ và sữa hạt không đường',
              dishes: ['Khoai lang luộc (1/2 củ vừa)', 'Sữa hạt óc chó/đậu nành không đường (200 ml)', '1 quả trứng luộc'],
              nutrition: { kcal: 315, carb: 30, protein: 14, fiber: 4.5, sodium: 140 },
              why: 'Chia nhỏ khẩu phần khoai và bổ sung sữa hạt không đường giúp đủ năng lượng mà không tăng đường đột ngột.',
              cookTip: 'Nên ăn trứng và uống sữa hạt trước khi ăn khoai.',
              groceries: ['Khoai lang (1 củ)', 'Sữa hạt không đường', 'Trứng gà'],
            },
          ],
          lunch: [
            {
              id: 'lg-d3-l1',
              title: 'Thịt luộc cuốn rau sống và canh bầu',
              dishes: ['Thịt nạc vai luộc thái mỏng (100 g)', 'Rau xà lách, dưa leo, rau thơm (1 đĩa lớn)', 'Canh bầu nấu tôm (1 bát)', 'Cơm gạo lứt (nửa bát nhỏ)'],
              nutrition: { kcal: 470, carb: 34, protein: 32, fiber: 7.2, sodium: 380 },
              why: 'Rau sống ăn kèm giúp làm chậm tốc độ tiêu hóa tinh bột, đồng thời bữa ăn không bị ngấy.',
              cookTip: 'Pha nước chấm nhạt với tỏi ớt chanh, không bỏ đường.',
              groceries: ['Thịt nạc vai (150 g)', 'Xà lách, dưa leo, rau thơm', 'Bầu non (1/2 quả)'],
            },
            {
              id: 'lg-d3-l2',
              title: 'Cá nục hấp cuốn cải xanh',
              dishes: ['Cá nục tươi hấp sả (1 con vừa)', 'Rau cải bẹ xanh luộc (1 đĩa)', 'Cơm trắng (nửa bát lưng)'],
              nutrition: { kcal: 460, carb: 35, protein: 33, fiber: 6.0, sodium: 390 },
              why: 'Cá biển nhỏ giàu chất béo lành mạnh, hấp nguyên vị không cần kho nước hàng có đường.',
              cookTip: 'Rửa sạch bụng cá với chút muối loãng rồi tráng kỹ nước sạch trước khi hấp.',
              groceries: ['Cá nục tươi (2 con nhỏ)', 'Cải bẹ xanh (1 bó)', 'Sả, gừng'],
            },
          ],
          dinner: [
            {
              id: 'lg-d3-d1',
              title: 'Canh rau ngót thịt bằm và nấm xào cải thìa',
              dishes: ['Canh rau ngót nấu thịt nạc (1 bát lớn)', 'Cải thìa xào nấm đông cô ít dầu (1 đĩa)', 'Cơm gạo lứt (nửa bát nhỏ)'],
              nutrition: { kcal: 385, carb: 32, protein: 22, fiber: 7.4, sodium: 340 },
              why: 'Nấm và rau ngót tạo độ ngọt tự nhiên, giúp bữa tối nhẹ nhàng, nhiều xơ và rất ít đường.',
              cookTip: 'Nấu rau ngót chín mềm kỹ để người lớn tuổi dễ nhai hơn.',
              groceries: ['Rau ngót (1 bó)', 'Thịt nạc bằm (100 g)', 'Cải thìa, nấm đông cô'],
            },
            {
              id: 'lg-d3-d2',
              title: 'Cá basa hấp bí xanh và canh rau má',
              dishes: ['Cá basa hấp bí xanh gừng sợi (110 g)', 'Canh rau má nấu tôm (1 bát)', 'Cơm trắng (nửa bát nhỏ)'],
              nutrition: { kcal: 395, carb: 30, protein: 28, fiber: 5.8, sodium: 320 },
              why: 'Bữa tối thanh mát, giàu đạm cá dễ tiêu và giữ mức tinh bột gọn gàng.',
              cookTip: 'Thái bí xanh lát mỏng trải dưới miếng cá để bí chín mềm đều cùng lúc với cá.',
              groceries: ['Cá basa phi lê (150 g)', 'Bí xanh (200 g)', 'Rau má (1 bó nhỏ)'],
            },
          ],
        },
      },
    ],
  },
};

// Dùng chung khung 3 ngày hợp lý cho chế độ "Món mềm" và "Cân đối" dựa trên bộ món Việt thân thuộc
MENU_BY_MODE['soft-food'] = {
  days: MENU_BY_MODE['low-salt'].days.map((d) => ({
    ...d,
    theme: d.day === 1 ? 'Mềm ấm, dễ nuốt' : d.day === 2 ? 'Chín nhừ, dễ tiêu hóa' : 'Nhẹ bụng, ít xương dăm',
  })),
};

MENU_BY_MODE.balanced = {
  days: MENU_BY_MODE['low-salt'].days.map((d) => ({
    ...d,
    theme: d.day === 1 ? 'Đủ 3 nhóm chất cho cả nhà' : d.day === 2 ? 'Đổi món dễ đi chợ' : 'Thanh đạm, ngon cơm',
  })),
};

export function getMenuForMode(modeId) {
  return MENU_BY_MODE[modeId] ?? MENU_BY_MODE['low-salt'];
}

export function inferModeFromProfile(profile) {
  if (!profile) return 'low-salt';
  const r = profile.restrictions ?? [];
  if (r.includes('ÍT_NGỌT')) return 'low-sugar';
  if (r.includes('MÓN_MỀM')) return 'soft-food';
  if (r.includes('ĂN_NHẠT')) return 'low-salt';
  return 'balanced';
}
