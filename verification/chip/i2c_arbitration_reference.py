"""Independent wired-AND rival and target for write-side arbitration checks."""
from protomodels.i2c import I2CTarget

class Rival:
    """Drive a dominant bit after the selected falling edge, then finish a bus."""
    def __init__(self, bit, period):
        self.bit=bit;self.period=period;self.falls=0;self.prev=1
        self.sda=1;self.phase='arbitrate';self.age=0;self.checked=0
        self.target=I2CTarget(0x50)

    def step(self, uo, out, oe, bus):
        scl=bus>>1&1
        target_scl,target_sda=self.target.step(scl,bus&1)
        if self.phase=='done':return {},{0:target_sda,1:target_scl}
        if self.phase=='arbitrate':
            if self.prev and not scl:
                self.falls+=1
                if self.falls==self.bit+1:self.sda=0
            self.prev=scl
            return {},{0:self.sda,1:1}
        assert oe&3==0,('drive after loss',self.bit,self.phase,self.age,oe)
        self.checked+=1
        self.age+=1
        if self.phase=='continue':
            # Winner transmits zero bits, then makes a STOP; loser must stay quiet.
            if self.age<(8-self.bit)*self.period:return {},{0:0,1:(self.age//(self.period//2))%2}
            self.phase='stop';self.age=0
        if self.phase=='stop':
            if self.age<self.period:return {},{0:0,1:0}
            if self.age<2*self.period:return {},{0:0,1:1}
            self.phase='done'
        return {},{0:1,1:1}


