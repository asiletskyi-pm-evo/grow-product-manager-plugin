type ButtonProps = {
  className?: string;
  label?: string;
};

function Button({ className, label = "Button" }: ButtonProps) {
  return (
    <div className={className || "bg-[#1a66e5] content-stretch flex items-start px-[16px] py-[10px] relative rounded-[8px]"} data-node-id="1:2" data-name="Button">
      <p className="font-semibold relative shrink-0 text-[14px] text-white whitespace-nowrap" data-node-id="1:3">
        {label}
      </p>
    </div>
  );
}

type CardRowProps = {
  className?: string;
  expiry?: string;
  number?: string;
};

function CardRow({ className, expiry = "00/00", number = "•••• 0000" }: CardRowProps) {
  return (
    <div className={className || 'bg-[#f2f5f7] content-stretch flex gap-[12px] h-[48px] items-start p-[12px] relative rounded-[8px] text-[14px] text-black w-[328px]'} data-node-id="1:4" data-name="Card row">
      <p className="relative shrink-0" data-node-id="1:5">
        {number}
      </p>
      <p className="relative shrink-0" data-node-id="1:6">
        {expiry}
      </p>
    </div>
  );
}

export default function Zorg() {
  return (
    <div className="bg-white content-stretch flex flex-col gap-[12px] items-start p-[16px] relative size-full" data-node-id="1:7" data-name="Zorg — Збережені картки">
      <p className="[word-break:break-word] font-semibold relative shrink-0 text-[20px] text-black whitespace-nowrap" data-node-id="1:8">
        Збережені картки
      </p>
      <CardRow className="[word-break:break-word] bg-[#f2f5f7] relative shrink-0 w-[328px]" expiry="12/27" number="•••• 4242" />
      <CardRow className="[word-break:break-word] bg-[#f2f5f7] relative shrink-0 w-[328px]" expiry="03/26" number="•••• 5555" />
      <p className="[word-break:break-word] font-normal relative shrink-0 text-[14px] text-black whitespace-nowrap" data-node-id="1:15">
        Зберегти картку для наступних покупок
      </p>
      <Button className="bg-[#1a66e5] content-stretch flex items-start px-[16px] py-[10px] relative rounded-[8px] shrink-0" label="Оплатити" />
      <p className="[word-break:break-word] font-normal relative shrink-0 text-[#d91a1a] text-[12px] whitespace-nowrap" data-node-id="1:18">
        Картку не збережено. Спробуйте ще раз.
      </p>
    </div>
  );
}
