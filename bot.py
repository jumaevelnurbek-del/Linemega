

      - name: Bot tokenini tekshirish
        env:
          BOT_TOKEN: ${{ secrets.BOT_TOKEN }}
        run: |
          if [ -z "$BOT_TOKEN" ]; then
            echo "BOT_TOKEN BO'SH!"
            exit 1
          else
            echo "BOT_TOKEN MUVAFFAQIYATLI ULANDI!"
          fi

      - name: Botni ishga tushirish
        env:
          BOT_TOKEN: ${{ secrets.BOT_TOKEN }}
        run: python bot.py
